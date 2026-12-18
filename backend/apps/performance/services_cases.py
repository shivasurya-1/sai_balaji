"""
Review Case lifecycle: open, decide, close, and the timeline. Only Admin (performance.admin) drives a case; the views check
that permission, these services check the case's own rules (one open case per person and type, no deciding a closed case …).
"""
from __future__ import annotations

import logging
from datetime import date

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.performance.models_cases import (
    CASE_CLOSED, CASE_CYCLE, CASE_DECIDED, CASE_GENERAL, CASE_OPEN, CASE_PROBATION, CASE_PROMOTION, CASE_SALARY_CORRECTION, CASE_TYPE_PREFIX,
    OUTCOME_RECORDED, REQ_CANCELLED, REQ_WAITING, RATING_LABELS, CaseDecision, CaseEvent, ReviewCase,
)

logger = logging.getLogger(__name__)

ADMIN_PERMISSION = 'performance.admin'
OPENABLE_TYPES = {CASE_GENERAL, CASE_PROBATION, CASE_SALARY_CORRECTION, CASE_PROMOTION}  # cycles open their own cases


class CaseError(Exception):
    """A rule of the case was broken; `message` is shown to the user as it is."""

    def __init__(self, message: str, http_status: int = 400):
        super().__init__(message)
        self.message = message
        self.http_status = http_status


def is_review_admin(user) -> bool:
    from core.permissions import has_perm
    return bool(user and user.is_authenticated and has_perm(user, ADMIN_PERMISSION))


def is_case_admin(user, case: ReviewCase) -> bool:
    """A review admin whose data scope (company / region / branch) covers the case's employee. A review admin outside
    that scope is treated like anyone else on that case."""
    from core.access import employee_in_scope
    return is_review_admin(user) and employee_in_scope(user, case.employee)


def scope_cases(user, cases):
    """`cases` narrowed to employees inside `user`'s data scope."""
    from apps.accounts.models import User
    from core.access import employees_in_scope
    return cases.filter(employee__in=User.objects.filter(employees_in_scope(user)).values('pk'))


def has_company_review_scope(user) -> bool:
    """Company-wide review work (cycles that open reviews across branches, the daily rule run) needs company scope."""
    from core.access import SCOPE_COMPANY, data_scope, is_full_access
    return is_review_admin(user) and (is_full_access(user) or data_scope(user) == SCOPE_COMPANY)


def add_event(case: ReviewCase, actor, kind: str, text: str) -> CaseEvent:
    return CaseEvent.objects.create(case=case, actor=actor, kind=kind, text=text[:300])


def _next_number(case_type: str) -> str:
    prefix = f'{CASE_TYPE_PREFIX.get(case_type, "REV")}-{timezone.localdate().year}-'
    last = (ReviewCase.objects.filter(number__startswith=prefix).order_by('-number').values_list('number', flat=True).first())
    sequence = int(last.rsplit('-', 1)[1]) + 1 if last else 1
    return f'{prefix}{sequence:04d}'


def open_case(*, employee, actor, case_type: str = CASE_GENERAL, title: str = '', due_date: date | None = None,
              period_start: date | None = None, period_end: date | None = None, reason: str = '',
              allow_cycle: bool = False) -> ReviewCase:
    """Open a case for `employee`. Refuses a second open case of the same type for the same person. Cycle reviews are
    opened only by launching a cycle (allow_cycle), never directly."""
    if case_type not in OPENABLE_TYPES and not (allow_cycle and case_type == CASE_CYCLE):
        raise CaseError('This kind of review cannot be started here yet.')
    if not employee.is_active:
        raise CaseError('This employee is not active.')
    if actor and employee.pk == actor.pk and not actor.is_superuser:
        raise CaseError('You cannot start a review of yourself. Ask the SuperAdmin.', http_status=403)
    if ReviewCase.objects.filter(employee=employee, case_type=case_type, status=CASE_OPEN).exists():
        raise CaseError(f'{employee.full_name} already has an open review of this kind.')
    title = title.strip() or f'Review — {employee.full_name}'
    for _attempt in range(3):  # two Admins opening at the same moment get different numbers
        try:
            with transaction.atomic():
                case = ReviewCase.objects.create(
                    number=_next_number(case_type), case_type=case_type, employee=employee, title=title[:200],
                    due_date=due_date, period_start=period_start, period_end=period_end, opened_by=actor,
                    opened_reason=reason[:200] or 'Started by Admin',
                )
                add_event(case, actor, 'opened', f'Review opened by {actor.full_name if actor else "the system"}')
                logger.info('Review case %s opened for %s', case.number, employee.employee_id)
                return case
        except IntegrityError:
            continue
    raise CaseError('Could not number the review; please try again.')


def _cancel_waiting(case: ReviewCase, actor, why: str) -> int:
    waiting = list(case.requests.filter(status=REQ_WAITING).select_related('person'))
    for request in waiting:
        request.status = REQ_CANCELLED
        request.save(update_fields=['status', 'updated_at'])
        add_event(case, actor, 'input_cancelled', f'Request to {request.person.full_name} withdrawn ({why})')
    return len(waiting)


@transaction.atomic
def decide_case(case: ReviewCase, *, actor, rating: int | None, note: str, effective_date: date | None = None,
                outcome: str = OUTCOME_RECORDED, payload: dict | None = None) -> CaseDecision:
    """Record Admin's decision and apply its outcome, all or nothing. Requests still waiting are withdrawn: Admin may decide
    without them. Which outcomes a case can have depends on its type (OUTCOMES_BY_TYPE); applying one (confirming, extending
    probation …) lives in services_case_outcomes and raises CaseError to undo the whole decision."""
    from apps.performance.services_case_outcomes import OUTCOMES_BY_TYPE, apply_outcome
    case = ReviewCase.objects.select_for_update().get(pk=case.pk)
    if case.status != CASE_OPEN:
        raise CaseError('This review is no longer open.')
    if case.employee_id == getattr(actor, 'pk', None) and not actor.is_superuser:
        raise CaseError('You cannot decide your own review. Ask the SuperAdmin.', http_status=403)
    if outcome not in OUTCOMES_BY_TYPE.get(case.case_type, {OUTCOME_RECORDED}):
        raise CaseError('Choose one of the outcomes offered for this review.')
    from apps.hrms.services_probation_confirm import MANUAL_CONFIRMATION_OFF, is_automatic
    if outcome == 'confirm' and is_automatic():   # Settings > Leave rules: confirmation happens only after probation, daily
        raise CaseError(MANUAL_CONFIRMATION_OFF)
    if rating is not None and rating not in RATING_LABELS:
        raise CaseError('The rating must be between 1 and 5.')
    if not note.strip():
        raise CaseError('Add a short note explaining the decision.')
    _cancel_waiting(case, actor, 'decided without it')
    decision = CaseDecision.objects.create(case=case, outcome=outcome, rating=rating, note=note.strip(), payload=payload or {},
                                           effective_date=effective_date, decided_by=actor, decided_at=timezone.now())
    summary = apply_outcome(case, decision, actor)
    case.status = CASE_DECIDED
    case.save(update_fields=['status', 'updated_at'])
    rating_text = f' — {rating} {RATING_LABELS[rating]}' if rating else ''
    add_event(case, actor, 'decided', f'Decision by {actor.full_name}: {summary}{rating_text}')
    logger.info('Review case %s decided by %s (%s)', case.number, actor.email, outcome)
    return decision


@transaction.atomic
def close_case(case: ReviewCase, *, actor, reason: str) -> ReviewCase:
    """Close an open case without a decision (for example, the employee left). A reason is required."""
    case = ReviewCase.objects.select_for_update().get(pk=case.pk)
    if case.status != CASE_OPEN:
        raise CaseError('This review is no longer open.')
    if not reason.strip():
        raise CaseError('Say why the review is being closed.')
    _cancel_waiting(case, actor, 'review closed')
    case.status = CASE_CLOSED
    case.closed_at = timezone.now()
    case.close_reason = reason.strip()[:300]
    case.save(update_fields=['status', 'closed_at', 'close_reason', 'updated_at'])
    add_event(case, actor, 'closed', f'Review closed: {case.close_reason}')
    return case

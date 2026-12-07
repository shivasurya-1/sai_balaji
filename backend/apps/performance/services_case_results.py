"""
Phase 8: the employee's result. Nothing reaches the employee until Admin shares it. The employee then sees the outcome,
rating, Admin's note and effective date (never anyone's input) and acknowledges it. The notification links to My reviews.
"""
from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from apps.performance.models_cases import CASE_DECIDED, OUTCOME_CHOICES, OUTCOME_NO_CHANGE, RATING_LABELS, CaseDecision, ReviewCase
from apps.performance.services_cases import CaseError, add_event

logger = logging.getLogger(__name__)
OUTCOME_LABELS = dict(OUTCOME_CHOICES)
# A pay change / promotion raised by a review ends in one of these; until then the result is not shared.
FINAL_ACTION_STATUSES = ('applied', 'rejected', 'cancelled', 'failed')


@transaction.atomic
def share_result(case: ReviewCase, *, actor) -> CaseDecision:
    # Re-read under a lock: the caller's case object may predate the decision (decide_case works on its own fresh copy).
    case = ReviewCase.objects.select_for_update().select_related('employee').get(pk=case.pk)
    decision = CaseDecision.objects.select_for_update().filter(case=case).first()
    if case.status != CASE_DECIDED or decision is None:
        raise CaseError('Only a decided review can be shared.')
    if decision.shared_at:
        raise CaseError('This result is already shared.')
    pay = decision.payload or {}
    if pay.get('action_request_id') and pay.get('action_status') not in FINAL_ACTION_STATUSES:
        raise CaseError('Share it once the pay change or promotion has been approved (or turned down).')
    decision.shared_at = timezone.now()
    decision.save(update_fields=['shared_at', 'updated_at'])
    add_event(case, actor, 'shared', f'Result shared with {case.employee.full_name} by {actor.full_name}')
    from apps.performance.services_case_notify import TYPE_UPDATE, _notify
    transaction.on_commit(lambda: _notify(case.employee, 'Your review result is ready',
                                          'Open My reviews to see it and acknowledge.', TYPE_UPDATE, case))
    return decision


@transaction.atomic
def acknowledge(case: ReviewCase, *, user) -> CaseDecision:
    decision = CaseDecision.objects.select_for_update().filter(case=case).first()
    if case.employee_id != user.pk or decision is None or not decision.shared_at:
        raise CaseError('Review not found.', http_status=404)
    if decision.acknowledged_at:
        return decision
    decision.acknowledged_at = timezone.now()
    decision.save(update_fields=['acknowledged_at', 'updated_at'])
    add_event(case, user, 'acknowledged', f'{user.full_name} acknowledged the result')
    return decision


def employee_result(case: ReviewCase) -> dict:
    """What the employee sees: no inputs, no names of anyone asked, only Admin's decision."""
    decision = case.decision
    payload = decision.payload or {}
    is_applied = payload.get('action_status') == 'applied'
    # A pay change or promotion that was turned down is shown to the employee as "no change", never as the rise.
    outcome = OUTCOME_NO_CHANGE if payload.get('action_request_id') and not is_applied else decision.outcome
    return {
        'id': str(case.pk), 'number': case.number, 'title': case.title, 'case_type': case.case_type,
        'period': {'start': case.period_start.isoformat() if case.period_start else None,
                   'end': case.period_end.isoformat() if case.period_end else None},
        'outcome': outcome, 'outcome_label': OUTCOME_LABELS.get(outcome, ''),
        'rating': decision.rating, 'rating_label': RATING_LABELS.get(decision.rating, ''), 'note': decision.note,
        'effective_date': decision.effective_date.isoformat() if decision.effective_date else None,
        'new_ctc': payload.get('annual_ctc') if is_applied else None,
        'new_position': payload.get('position_title') if is_applied else None,
        'shared_at': decision.shared_at.isoformat(),
        'acknowledged_at': decision.acknowledged_at.isoformat() if decision.acknowledged_at else None,
    }


def my_results(user) -> list[dict]:
    cases = (ReviewCase.objects.filter(employee=user, status=CASE_DECIDED, decision__shared_at__isnull=False)
             .select_related('decision').order_by('-decision__shared_at'))
    return [employee_result(case) for case in cases]

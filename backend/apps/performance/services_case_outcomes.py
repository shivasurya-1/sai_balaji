"""
What Admin's decision on a Review Case does. Called by services_cases.decide_case inside its transaction: raising CaseError
undoes the whole decision, so a review is never "decided" without its outcome actually applied.

Outcomes reuse the app's own tested paths (no second copy of their rules):
  - confirm      → the Confirmation action (accounts EmployeeConfirmView), as the deciding Admin;
  - extend       → User.probation_end_override (leave, attendance and payroll read it through services_leave_rules.probation_end);
  - not_confirm  → a Termination separation request (hrms SeparationRequestListCreateView), with its approval chain and clearances.
"""
from __future__ import annotations

import logging
from datetime import date

from django.utils import timezone

from apps.performance.models_cases import (
    CASE_CYCLE, CASE_GENERAL, CASE_PROBATION, CASE_PROMOTION, CASE_SALARY_CORRECTION, OUTCOME_CONFIRM, OUTCOME_EXTEND, OUTCOME_NO_CHANGE,
    OUTCOME_NOT_CONFIRM, OUTCOME_PAY_CHANGE, OUTCOME_PROMOTE, OUTCOME_RECORDED,
)
from apps.performance.services_cases import CaseError

logger = logging.getLogger(__name__)

OUTCOMES_BY_TYPE = {
    # An individual (off-cycle) review may end with an increment, a promotion, or nothing applied.
    CASE_GENERAL: {OUTCOME_RECORDED, OUTCOME_PAY_CHANGE, OUTCOME_PROMOTE},
    CASE_CYCLE: {OUTCOME_RECORDED, OUTCOME_PAY_CHANGE, OUTCOME_PROMOTE},
    CASE_PROBATION: {OUTCOME_CONFIRM, OUTCOME_EXTEND, OUTCOME_NOT_CONFIRM},
    CASE_SALARY_CORRECTION: {OUTCOME_PAY_CHANGE, OUTCOME_NO_CHANGE},
    CASE_PROMOTION: {OUTCOME_PROMOTE, OUTCOME_NO_CHANGE},
}


def _dispatch(view, method: str, kwargs: dict, data: dict, user):
    """Call an existing API view in-process as `user` (same approach as accounts.services_personnel_actions)."""
    from rest_framework.test import APIRequestFactory, force_authenticate
    request = getattr(APIRequestFactory(), method)('/internal/review-outcome/', data, format='json')
    force_authenticate(request, user=user)
    return view.as_view()(request, **kwargs)


def _refused(response, what: str) -> CaseError:
    message = (getattr(response, 'data', None) or {}).get('message') if isinstance(getattr(response, 'data', None), dict) else ''
    return CaseError(f'The {what} could not be applied: {message or "it was refused."}')


def current_probation_end(employee, settings_row=None) -> date | None:
    """Pass `settings_row` (the Leave Rules row) when asking for many people at once, so it is read only once."""
    from apps.hrms.services_leave_rules import probation_end
    return probation_end(employee, settings_row)


def _confirm(case, decision, actor) -> str:
    from apps.accounts.models import User
    from apps.accounts.views.employees_actions import EmployeeConfirmView
    employee = case.employee
    if employee.employment_status != User.EMPLOYMENT_STATUS_PROBATION:
        raise CaseError(f'{employee.full_name} is not on probation, so there is nothing to confirm.')
    effective = decision.effective_date or current_probation_end(employee) or timezone.localdate()
    response = _dispatch(EmployeeConfirmView, 'post', {'employee_id': employee.employee_id},
                         {'effective_date': effective.isoformat(), 'reason': 'probation_completed',
                          'remarks': f'Probation review {case.number}'}, actor)
    if response.status_code >= 400:
        raise _refused(response, 'confirmation')
    decision.effective_date = effective
    decision.save(update_fields=['effective_date', 'updated_at'])
    return f'confirmed from {effective:%d %b %Y}'


def _extend(case, decision, actor) -> str:
    from apps.accounts.models import AuditLog
    employee = case.employee
    raw = (decision.payload or {}).get('extend_to')
    try:
        new_end = date.fromisoformat(str(raw))
    except ValueError as exc:
        raise CaseError('Choose the new last day of probation.') from exc
    current = current_probation_end(employee)
    if new_end < timezone.localdate() or (current and new_end <= current):
        raise CaseError('The new probation end must be later than the current one and not in the past.')
    employee.probation_end_override = new_end
    employee.save(update_fields=['probation_end_override', 'updated_at'])
    AuditLog.objects.create(user=actor, action='probation_extended', module='employees', object_id=str(employee.pk),
                            changes={'employee_id': employee.employee_id, 'from': current.isoformat() if current else None,
                                     'to': new_end.isoformat(), 'review': case.number}, branch=employee.branch)
    decision.effective_date = new_end
    decision.save(update_fields=['effective_date', 'updated_at'])
    return f'probation extended to {new_end:%d %b %Y}'


def _not_confirm(case, decision, actor) -> str:
    from apps.hrms.views.separation import SeparationRequestListCreateView
    employee = case.employee
    today = timezone.localdate()
    last_day = max(today, current_probation_end(employee) or today)
    response = _dispatch(SeparationRequestListCreateView, 'post', {}, {
        'employee_id': employee.employee_id, 'separation_type': 'termination', 'reason': 'other',
        'reason_note': f'Probation not confirmed ({case.number})'[:200], 'request_date': today.isoformat(),
        'proposed_last_working_day': last_day.isoformat(), 'notice_period_days': 0, 'comments': decision.note,
    }, actor)
    if response.status_code >= 400:
        raise _refused(response, 'separation request')
    separation = (response.data or {}).get('data') or {}
    decision.payload = {**(decision.payload or {}), 'separation_id': str(separation.get('id', ''))}
    decision.effective_date = last_day
    decision.save(update_fields=['payload', 'effective_date', 'updated_at'])
    return f'not confirmed; separation request opened (last day {last_day:%d %b %Y})'


def apply_outcome(case, decision, actor) -> str:
    """Apply `decision` and return a short summary for the timeline."""
    if decision.outcome == OUTCOME_CONFIRM:
        return _confirm(case, decision, actor)
    if decision.outcome == OUTCOME_EXTEND:
        return _extend(case, decision, actor)
    if decision.outcome == OUTCOME_NOT_CONFIRM:
        return _not_confirm(case, decision, actor)
    if decision.outcome == OUTCOME_PAY_CHANGE:
        from apps.performance.services_case_pay import apply_pay_change
        return apply_pay_change(case, decision, actor)
    if decision.outcome == OUTCOME_PROMOTE:
        from apps.performance.services_case_pay import apply_promotion
        return apply_promotion(case, decision, actor)
    if decision.outcome == OUTCOME_NO_CHANGE:
        return 'no change to pay or position'
    return 'decision recorded'

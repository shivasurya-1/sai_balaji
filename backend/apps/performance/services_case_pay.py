"""
Pay outcomes of a review (off-cycle increment, salary correction, market correction, promotion). Admin decides; the change is
NOT applied by the review itself. It raises the existing Personnel Action (accounts.services_personnel_actions) with Admin as
the maker, so a second person approves it on that action's own route (pay change: HR, then Payroll; promotion: another Admin
or the SuperAdmin) and Payroll applies exactly Admin's amounts. Maker-checker stays where it already is.

When that action is applied, `on_action_saved` books the arrears (or recovery) for months already paid
(payroll.services_revision_arrears) and writes both onto the review's timeline.
"""
from __future__ import annotations

import logging
from decimal import Decimal, InvalidOperation

from django.db import transaction

from apps.performance.models_cases import OUTCOME_PAY_CHANGE, OUTCOME_PROMOTE, CaseDecision
from apps.performance.services_cases import CaseError, add_event

logger = logging.getLogger(__name__)


def pay_reasons() -> dict:
    from apps.payroll.models import EmployeeSalaryConfig
    return {code: label for code, label in EmployeeSalaryConfig.REASON_CHOICES if code != EmployeeSalaryConfig.REASON_INITIAL}


def promotion_reasons() -> dict:
    from apps.accounts.services_personnel_actions import valid_reasons
    from apps.accounts.models_personnel_action import PersonnelActionRequest as PAR
    return valid_reasons(PAR.TYPE_PROMOTION)


def clean_ctc(value, *, required: bool) -> Decimal | None:
    raw = str(value if value is not None else '').replace(',', '').strip()
    if not raw:
        if required:
            raise CaseError('Enter the new annual CTC.')
        return None
    try:
        amount = Decimal(raw)
    except InvalidOperation as exc:
        raise CaseError('The annual CTC must be a number.') from exc
    if amount <= 0 or amount > Decimal('100000000'):
        raise CaseError('Enter an annual CTC greater than zero.')
    return amount.quantize(Decimal('1'))


def current_ctc(employee) -> Decimal | None:
    from apps.payroll.models import EmployeeSalaryConfig
    row = EmployeeSalaryConfig.objects.filter(employee=employee, is_active=True).order_by('-effective_from', '-created_at').first()
    return row.annual_ctc if row else None


def _raise_action(actor, employee, body: dict):
    from apps.accounts.services_personnel_actions import ActionRequestError, raise_request
    try:
        return raise_request(actor, employee, body)
    except ActionRequestError as exc:
        raise CaseError(exc.message, http_status=exc.http_status) from exc


def apply_pay_change(case, decision, actor) -> str:
    """Raise a Pay change action for Admin's new CTC; the decision keeps its id, the CTC before and the arrears preview."""
    from apps.accounts.models_personnel_action import PersonnelActionRequest as PAR
    from apps.payroll.services_revision_arrears import revision_arrears
    payload = decision.payload or {}
    new_ctc = clean_ctc(payload.get('annual_ctc'), required=True)
    reason = str(payload.get('reason') or '')
    if reason not in pay_reasons():
        raise CaseError('Choose why the pay is changing.')
    if decision.effective_date is None:
        raise CaseError('Choose the date the new pay starts.')
    before = current_ctc(case.employee)
    if before is not None and new_ctc == before:
        raise CaseError('The new CTC is the same as the current one.')
    action = _raise_action(actor, case.employee, {'action_type': PAR.TYPE_PAY_CHANGE, 'reason': reason,
                                                  'effective_from': decision.effective_date.isoformat(), 'annual_ctc': str(new_ctc)})
    preview = revision_arrears(case.employee, new_ctc, decision.effective_date)
    decision.payload = {**payload, 'annual_ctc': str(new_ctc), 'previous_ctc': str(before) if before is not None else None,
                        'action_request_id': str(action.pk), 'arrears_preview': preview}
    decision.save(update_fields=['payload', 'updated_at'])
    return (f'pay change to ₹{new_ctc:,.0f} a year from {decision.effective_date:%d %b %Y} sent for approval '
            f'({" → ".join(step["label"] for step in action.steps)})')


def apply_promotion(case, decision, actor) -> str:
    """Raise a Promotion action for the chosen position (and new CTC, if any)."""
    from apps.accounts.models import Position
    from apps.accounts.models_personnel_action import PersonnelActionRequest as PAR
    from apps.payroll.services_revision_arrears import revision_arrears
    payload = decision.payload or {}
    position = Position.objects.filter(pk=str(payload.get('position') or '') or None, is_active=True).first()
    if position is None:
        raise CaseError('Choose the new position.')
    reason = str(payload.get('reason') or '')
    if reason not in promotion_reasons():
        raise CaseError('Choose why the person is being promoted.')
    if decision.effective_date is None:
        raise CaseError('Choose the date the promotion starts.')
    new_ctc = clean_ctc(payload.get('annual_ctc'), required=False)
    body = {'action_type': PAR.TYPE_PROMOTION, 'reason': reason, 'effective_from': decision.effective_date.isoformat(),
            'position': str(position.pk)}
    if new_ctc is not None:
        body['annual_ctc'] = str(new_ctc)
    action = _raise_action(actor, case.employee, body)
    before = current_ctc(case.employee)
    decision.payload = {**payload, 'position': str(position.pk), 'position_title': position.title,
                        'annual_ctc': str(new_ctc) if new_ctc is not None else None,
                        'previous_ctc': str(before) if before is not None else None, 'action_request_id': str(action.pk),
                        'arrears_preview': revision_arrears(case.employee, new_ctc, decision.effective_date) if new_ctc else None}
    decision.save(update_fields=['payload', 'updated_at'])
    return f'promotion to {position.title} from {decision.effective_date:%d %b %Y} sent for approval'


def _approver(action):
    from apps.accounts.models import User
    decided = [step for step in action.steps if step.get('status') == 'approved' and step.get('decided_by_id')]
    return User.objects.filter(pk=decided[-1]['decided_by_id']).first() if decided else None


def _book_arrears(decision, action) -> str:
    """Recalculate at apply time (more months may have been paid since the decision) and book the adjustment."""
    from apps.payroll.services_revision_arrears import post_revision_arrears, revision_arrears
    new_ctc = (action.payload or {}).get('annual_ctc')
    if not new_ctc:
        return ''
    from apps.accounts.models import AuditLog
    employee = decision.case.employee
    preview = revision_arrears(employee, Decimal(str(new_ctc)), action.effective_from)
    label = f'Arrears — {decision.case.number} (from {action.effective_from:%d %b %Y})'
    # Booked by the system, not by the last approver: the approvers agreed the new CTC, not this amount (worked out now).
    adjustment = post_revision_arrears(employee, preview, created_by=None, label=label)
    decision.payload = {**(decision.payload or {}), 'arrears_applied': preview,
                        'arrears_adjustment_id': str(adjustment.pk) if adjustment else None}
    decision.save(update_fields=['payload', 'updated_at'])
    if adjustment is None:
        return ' No months already paid needed arrears.'
    AuditLog.objects.create(user=None, action='review_arrears_booked', module='payroll', object_id=str(adjustment.pk),
                            changes={'review': decision.case.number, 'action_request': str(action.pk), 'type': adjustment.type,
                                     'amount': str(adjustment.amount), 'month': adjustment.month.isoformat(),
                                     'previewed_at_decision': (decision.payload.get('arrears_preview') or {}).get('total')},
                            branch=employee.branch or '')
    kind = 'Arrears' if adjustment.type == adjustment.ARREAR else 'Recovery'
    return (f' {kind} of ₹{adjustment.amount:,.2f} added to the {adjustment.month:%B %Y} payroll; Payroll can check or'
            f' change it under Payroll → Adjustments before that month is processed.')


def on_action_saved(action) -> None:
    """post_save of a Personnel Action: when one raised by a review is applied, rejected or fails, tell the review."""
    from apps.accounts.models_personnel_action import PersonnelActionRequest as PAR
    if action.status == PAR.STATUS_PENDING:
        return
    decision = (CaseDecision.objects.select_related('case__employee')
                .filter(outcome__in=[OUTCOME_PAY_CHANGE, OUTCOME_PROMOTE], payload__action_request_id=str(action.pk)).first())
    if decision is None or (decision.payload or {}).get('action_status') == action.status:
        return
    decision.payload = {**(decision.payload or {}), 'action_status': action.status}
    decision.save(update_fields=['payload', 'updated_at'])
    approver = _approver(action)
    if action.status == PAR.STATUS_APPLIED:
        try:
            with transaction.atomic():
                extra = _book_arrears(decision, action)
        except Exception:  # the pay change itself is applied; never undo it because arrears could not be worked out
            logger.exception('Arrears for review %s could not be booked', decision.case.number)
            extra = ' Arrears could not be worked out automatically: Payroll must add them by hand.'
        add_event(decision.case, approver, 'applied', f'Approved and applied by {approver.full_name if approver else "Payroll"}.{extra}')
    else:
        label = dict(PAR.STATUS_CHOICES).get(action.status, action.status)
        note = f': {action.decision_note or action.apply_error}' if (action.decision_note or action.apply_error) else ''
        add_event(decision.case, approver, 'not_applied', f'The change was not applied — {label}{note}'[:300])


def connect_signals() -> None:
    from django.db.models.signals import post_save

    from apps.accounts.models_personnel_action import PersonnelActionRequest
    post_save.connect(lambda sender, instance, **kwargs: on_action_saved(instance), sender=PersonnelActionRequest,
                      weak=False, dispatch_uid='performance_review_pay_action')


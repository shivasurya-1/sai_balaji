"""Changes HR makes to a running loan: a different amount for a month (or from now on), a month the employee did not pay,
repayments outside payroll with proof, closing the loan, and voiding a wrong entry.

Every change locks the loan, adjusts what is recorded, rebuilds the schedule (services_loan_schedule) and, when the month is
already on a calculated payroll, updates that payslip too."""
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.payroll.models import (
    EmployeeLoan, EmployeePayslip, LoanEmiSchedule, LoanPayment, LoanType, PayrollCycle, PayrollSettings, SalaryTransferBatch,
)
from apps.payroll.services_loan_schedule import (
    ZERO, LoanRequestError, LoanState, _row_key, money, monthly_rate, rebuild_schedule, split_instalment,
    state_after, total_left,
)
from apps.payroll.services_payslip_requests import MAX_SIGNED_COPY_BYTES, SIGNED_COPY_TYPES
from core.file_validation import validate_file_content

def _rs(amount: Decimal) -> str:
    """An amount in a message: ₹1,25,000.00."""
    from apps.payroll.services_loan_documents import rupees
    return rupees(amount).replace('Rs. ', '₹')


PENDING, SKIPPED = LoanEmiSchedule.STATUS_PENDING, LoanEmiSchedule.STATUS_SKIPPED


# ── the payslip of a calculated payroll ──────────────────────────────────────
def cycle_lock_reason(cycle: PayrollCycle | None) -> str | None:
    """Why this payroll's loan deductions can no longer change, or None while they still can."""
    if cycle is None or cycle.status == PayrollCycle.STATUS_CANCELLED:
        return None
    if cycle.status != PayrollCycle.STATUS_PAYSLIPS_GENERATED:
        return 'The payslips of this payroll are already released. Change the next month instead.'
    if SalaryTransferBatch.objects.filter(cycle=cycle, status=SalaryTransferBatch.STATUS_CONFIRMED).exists():
        return 'The salary transfer of this payroll is already confirmed. Change the next month instead.'
    return None


def refresh_payslip_recovery(cycle: PayrollCycle, employee_id) -> None:
    """Put the loan instalments now on this cycle onto the employee's calculated payslip."""
    from apps.payroll.engine.legacy import LOAN_RECOVERY_LABEL, ROUNDING_LABEL, _round_rupee

    payslip = EmployeePayslip.objects.select_for_update().filter(cycle=cycle, employee_id=employee_id).first()
    if payslip is None:
        return
    if payslip.status != EmployeePayslip.STATUS_DRAFT:
        raise LoanRequestError('This payslip is already released to the employee. Change the next month instead.')
    due = sum(LoanEmiSchedule.objects.filter(deducted_in_cycle=cycle, status=PENDING, loan__employee_id=employee_id)
              .values_list('emi_amount', flat=True), ZERO)
    deductions = dict(payslip.other_deductions or {})
    before = money(str(deductions.pop(LOAN_RECOVERY_LABEL, 0)))
    rounding_before = money(str(deductions.pop(ROUNDING_LABEL, 0)))
    if due == before:
        return
    exact_net = payslip.net_pay + rounding_before + before - due
    if exact_net < 0 and due > before:
        raise LoanRequestError(f'The pay this month leaves only {_rs(payslip.net_pay + rounding_before + before)} for loan recovery.')
    settings_row = PayrollSettings.objects.first()
    net = _round_rupee(exact_net, settings_row.net_pay_rounding if settings_row else PayrollSettings.ROUNDING_NONE)
    rounding = exact_net - net
    if due:
        deductions[LOAN_RECOVERY_LABEL] = float(due)
    if rounding:
        deductions[ROUNDING_LABEL] = float(rounding)
    payslip.total_deductions += (due - before) + (rounding - rounding_before)
    payslip.other_deductions, payslip.net_pay = deductions, net
    payslip.save(update_fields=['other_deductions', 'total_deductions', 'net_pay', 'updated_at'])


# ── this month's amount ──────────────────────────────────────────────────────
def _lock_active(loan_id) -> EmployeeLoan:
    loan = EmployeeLoan.objects.select_for_update().get(pk=loan_id)
    if loan.status != EmployeeLoan.STATUS_ACTIVE:
        raise LoanRequestError('This loan is closed.')
    return loan


def _state_before(loan: EmployeeLoan, row: LoanEmiSchedule) -> LoanState:
    earlier = [other for other in loan.emi_schedule.all() if other.pk != row.pk and _row_key(other) < _row_key(row)]
    return state_after(loan, earlier)


@transaction.atomic
def change_instalment(row: LoanEmiSchedule, amount: Decimal, *, reason: str = '', from_now_on: bool = False) -> LoanEmiSchedule:
    """Deduct `amount` for this month instead (0: the employee does not pay this month). What is short or extra moves to the
    end of the schedule; `from_now_on` makes it the agreed monthly amount for every month after it too."""
    loan = _lock_active(row.loan_id)
    if loan.is_flexible:
        raise LoanRequestError('This loan has no monthly plan. Enter what is recovered in the payroll run instead.')
    row = LoanEmiSchedule.objects.select_for_update(of=('self',)).select_related('deducted_in_cycle').get(pk=row.pk)
    cycle = row.deducted_in_cycle
    if row.status not in (PENDING, SKIPPED):
        raise LoanRequestError('This instalment is already recovered or postponed.')
    if row.status == SKIPPED and row.due_date < timezone.localdate() and cycle is None:
        raise LoanRequestError('That month is over. Record a repayment instead.')
    lock = cycle_lock_reason(cycle)
    if lock:
        raise LoanRequestError(lock)
    amount = money(amount)
    if amount < 0 or (from_now_on and amount == 0):
        raise LoanRequestError('The monthly amount must be more than zero.' if from_now_on else 'The amount cannot be negative.')
    if row.status == PENDING and amount == row.emi_amount and not from_now_on:
        raise LoanRequestError(f'{_rs(amount)} is already the amount for this month.')
    state = _state_before(loan, row)
    left = total_left(loan, state)
    if amount > left:
        raise LoanRequestError(f'{_rs(amount)} is more than the balance. Only {_rs(left)} is left to repay by this month.')

    if row.original_amount is None:
        row.original_amount = row.emi_amount
    row.change_note = (reason or '').strip()[:255]
    if amount == 0:
        row.status, row.emi_amount = SKIPPED, row.original_amount   # kept to show what was due
        row.principal_component = row.interest_component = ZERO
    else:
        row.status = PENDING
        row.principal_component, row.interest_component = split_instalment(loan, state, amount)
        row.emi_amount = amount
    row.save()
    if from_now_on:
        loan.monthly_installment = amount
        loan.save(update_fields=['monthly_installment', 'updated_at'])
    rebuild_schedule(loan, after=row)
    if cycle is not None and cycle.status != PayrollCycle.STATUS_CANCELLED:
        refresh_payslip_recovery(cycle, loan.employee_id)
    return row


# ── repayments outside payroll ───────────────────────────────────────────────
def _unpaid_interest(loan: EmployeeLoan, settled: list, on: date) -> tuple[Decimal, date]:
    """Reducing interest of months that are over on this day and did not cover it, and the day it is counted up to. A month
    still to come (already marked as not paid, say) has not charged any interest yet."""
    over = [row for row in settled if row.due_date <= on]
    return state_after(loan, over).carry, max([loan.disbursement_date] + [row.due_date for row in over])


def payoff(loan: EmployeeLoan, on: date) -> dict:
    """What settles the loan on this day: the principal, and the interest up to then (flat interest is owed in full)."""
    settled = [row for row in loan.emi_schedule.all() if row.status != PENDING]
    state = state_after(loan, settled)
    interest = state.flat_left
    if loan.interest[0] == LoanType.INTEREST_REDUCING:
        carried, since = _unpaid_interest(loan, settled, on)
        interest = carried + money(state.balance * monthly_rate(loan) * 12 / 365 * (on - since).days)
    return {'principal': state.balance, 'interest': interest, 'total': state.balance + interest}


def check_proof(upload) -> None:
    """The proof is optional; one that is attached must be a real PDF or picture."""
    if upload is None:
        return
    if upload.size > MAX_SIGNED_COPY_BYTES:
        raise LoanRequestError('The proof must be under 5 MB.')
    content_type = getattr(upload, 'content_type', '')
    if content_type not in SIGNED_COPY_TYPES:
        raise LoanRequestError('The proof must be a PDF, JPG or PNG file.')
    problem = validate_file_content(upload, content_type)
    if problem:
        raise LoanRequestError(problem)


def _take_off_open_payroll(loan: EmployeeLoan) -> None:
    """The loan is being settled: its instalments leave a payroll that is calculated but not released."""
    reserved = list(loan.emi_schedule.filter(status=PENDING, deducted_in_cycle__isnull=False).select_related('deducted_in_cycle'))
    cycles = {row.deducted_in_cycle_id: row.deducted_in_cycle for row in reserved}
    for cycle in cycles.values():
        lock = cycle_lock_reason(cycle)
        if lock:
            raise LoanRequestError('An instalment is on a payroll whose payslips are released. Finish that payroll first, then close the loan.')
    loan.emi_schedule.filter(pk__in=[row.pk for row in reserved]).update(deducted_in_cycle=None)
    for cycle in cycles.values():
        refresh_payslip_recovery(cycle, loan.employee_id)


def _check_payment(loan: EmployeeLoan, amount: Decimal, paid_on: date, method: str, reference: str, proof) -> None:
    if method not in LoanPayment.METHODS:
        raise LoanRequestError('Choose how the employee paid.')
    if method != LoanPayment.METHOD_CASH and not reference:
        raise LoanRequestError('Give the transaction or cheque number.')
    if reference and loan.payments.filter(reference_number__iexact=reference, voided_at__isnull=True).exists():
        raise LoanRequestError(f'A payment with number {reference} is already recorded on this loan.')
    if not loan.disbursement_date <= paid_on <= timezone.localdate():
        raise LoanRequestError('The payment date must be between the day the loan was given and today.')
    if amount <= 0:
        raise LoanRequestError('The amount must be more than zero.')
    check_proof(proof)


@transaction.atomic
def record_payment(loan: EmployeeLoan, *, amount: Decimal, paid_on: date, method: str, actor, proof=None, reference_number='',
                   notes='', closes_loan=False, waive_interest=False) -> LoanPayment:
    """Cash or an online payment instead of a payroll deduction. A part payment lowers the balance and the loan ends sooner;
    with `closes_loan` it must settle the loan in full."""
    loan = _lock_active(loan.pk)
    amount = money(amount)
    reference = (reference_number or '').strip()[:100]
    _check_payment(loan, amount, paid_on, method, reference, proof)

    waived = ZERO
    if closes_loan:
        _take_off_open_payroll(loan)
        due = payoff(loan, paid_on)
        waived = due['interest'] if waive_interest else ZERO
        needed = due['total'] - waived
        if amount != needed:
            raise LoanRequestError(f'Closing the loan on {paid_on:%d %b %Y} needs exactly {_rs(needed)}.')
        principal, interest = due['principal'], due['interest'] - waived
    else:
        # Instalments already on a payroll stay there; the payment covers what is left after them.
        promised = [row for row in loan.emi_schedule.all() if row.status != PENDING or row.deducted_in_cycle_id]
        balance, carried = state_after(loan, promised).balance, _unpaid_interest(loan, promised, paid_on)[0]
        if amount > balance + carried:
            raise LoanRequestError(f'{_rs(amount)} is more than the balance. {_rs(balance + carried)} settles the loan.')
        if amount == balance + carried:
            raise LoanRequestError('This pays the whole balance. Choose "Everything, close the loan" instead.')
        interest = min(carried, amount)
        principal = amount - interest

    payment = LoanPayment.objects.create(
        loan=loan, amount=amount, principal_component=principal, interest_component=interest, interest_waived=waived,
        paid_on=paid_on, method=method, reference_number=reference, proof=proof,
        proof_name=(getattr(proof, 'name', '') or 'proof')[:255] if proof else '', notes=(notes or '').strip()[:255],
        is_closing=closes_loan, recorded_by=actor,
    )
    loan.outstanding_balance = max(ZERO, loan.outstanding_balance - principal)
    if closes_loan:
        loan.emi_schedule.filter(status=PENDING).delete()
        loan.status, loan.closed_on = EmployeeLoan.STATUS_CLOSED, paid_on
        loan.save(update_fields=['outstanding_balance', 'status', 'closed_on', 'updated_at'])
    else:
        loan.save(update_fields=['outstanding_balance', 'updated_at'])
        rebuild_schedule(loan)
    return payment


@transaction.atomic
def void_payment(payment: LoanPayment, *, reason: str, actor) -> LoanPayment:
    """A repayment recorded by mistake: kept in the history, taken out of the balance. Re-opens a loan it had closed."""
    loan = EmployeeLoan.objects.select_for_update().get(pk=payment.loan_id)
    payment = LoanPayment.objects.select_for_update().get(pk=payment.pk)
    if payment.voided_at:
        raise LoanRequestError('This payment is already cancelled.')
    if not (reason or '').strip():
        raise LoanRequestError('Say why the payment is cancelled.')
    if loan.status == EmployeeLoan.STATUS_FORECLOSED or (loan.status == EmployeeLoan.STATUS_CLOSED and not payment.is_closing):
        raise LoanRequestError('This loan was closed after that payment. Cancel the closing payment first.')
    payment.voided_at, payment.voided_by, payment.void_reason = timezone.now(), actor, reason.strip()[:255]
    payment.save(update_fields=['voided_at', 'voided_by', 'void_reason', 'updated_at'])
    loan.outstanding_balance += payment.principal_component
    loan.status, loan.closed_on = EmployeeLoan.STATUS_ACTIVE, None
    loan.save(update_fields=['outstanding_balance', 'status', 'closed_on', 'updated_at'])
    rebuild_schedule(loan)
    return payment

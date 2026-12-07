"""Phase 7B Task F — loans and advances: EMI schedule generation, skip/defer, prepayment, F&F recovery.
Payroll cycles recover due instalments through reserve_cycle_emis / settle_cycle_emis / release_cycle_emis below."""
import math
from decimal import ROUND_HALF_UP, Decimal
from dateutil.relativedelta import relativedelta

from django.db import transaction
from django.db.models import Q

from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanType

TWO_PLACES = Decimal('0.01')


def _round(amount: Decimal) -> Decimal:
    return amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _equal_principal_schedule(principal: Decimal, tenure_months: int) -> list:
    """No-interest loans: principal split evenly, with any rounding
    remainder absorbed into the LAST installment so the sum is exact."""
    base = _round(principal / tenure_months)
    rows = [base] * tenure_months
    remainder = principal - (base * tenure_months)
    rows[-1] = _round(rows[-1] + remainder)
    return rows


def _fixed_installment_schedule(principal: Decimal, installment: Decimal) -> list:
    """A salary advance recovered at a set amount a month; the last instalment is whatever is left."""
    rows = []
    left = principal
    while left > 0:
        amount = min(installment, left)
        rows.append(_round(amount))
        left -= amount
    return rows


def _simple_interest_schedule(principal: Decimal, annual_rate: Decimal, tenure_months: int) -> list:
    """Flat/simple interest: interest computed once on the full principal
    for the full tenure, spread evenly; principal spread evenly too."""
    total_interest = _round(principal * annual_rate / 100 * Decimal(tenure_months) / 12)
    principal_rows = _equal_principal_schedule(principal, tenure_months)
    interest_per_month = _round(total_interest / tenure_months)
    rows = [(p, interest_per_month) for p in principal_rows[:-1]]
    last_interest = total_interest - (interest_per_month * (tenure_months - 1))
    rows.append((principal_rows[-1], last_interest))
    return rows


def _reducing_balance_schedule(principal: Decimal, annual_rate: Decimal, tenure_months: int) -> list:
    """Standard reducing-balance EMI: equal total EMI each month, interest
    computed on the outstanding balance, principal portion grows over
    time. Falls back to equal-principal/no-interest math if annual_rate is 0
    (division-by-zero guard, not a separate code path)."""
    if annual_rate == 0:
        return [(p, Decimal('0')) for p in _equal_principal_schedule(principal, tenure_months)]

    monthly_rate = annual_rate / 100 / 12
    # Standard EMI formula: P * r * (1+r)^n / ((1+r)^n - 1)
    factor = (1 + monthly_rate) ** tenure_months
    emi = _round(principal * monthly_rate * factor / (factor - 1))

    rows = []
    balance = principal
    for month in range(1, tenure_months + 1):
        interest = _round(balance * monthly_rate)
        if month == tenure_months:
            principal_component = balance  # absorb any rounding remainder in the final installment
        else:
            principal_component = _round(emi - interest)
        balance -= principal_component
        rows.append((principal_component, interest))
    return rows


@transaction.atomic
def generate_emi_schedule(loan: EmployeeLoan) -> list:
    """Idempotent — clears and regenerates this loan's own schedule rather
    than appending duplicates."""
    LoanEmiSchedule.objects.filter(loan=loan).delete()

    if loan.loan_type.interest_type == LoanType.INTEREST_NONE and loan.monthly_installment:
        rows = [(p, Decimal('0')) for p in _fixed_installment_schedule(loan.principal_amount, loan.monthly_installment)]
    elif loan.loan_type.interest_type == LoanType.INTEREST_NONE:
        rows = [(p, Decimal('0')) for p in _equal_principal_schedule(loan.principal_amount, loan.tenure_months)]
    elif loan.loan_type.interest_type == LoanType.INTEREST_SIMPLE:
        rows = _simple_interest_schedule(loan.principal_amount, loan.loan_type.interest_rate, loan.tenure_months)
    else:
        rows = _reducing_balance_schedule(loan.principal_amount, loan.loan_type.interest_rate, loan.tenure_months)

    created = []
    for i, (principal_component, interest_component) in enumerate(rows, start=1):
        due_date = loan.disbursement_date + relativedelta(months=i)  # first EMI due one month after disbursement
        created.append(LoanEmiSchedule.objects.create(
            loan=loan, installment_number=i, due_date=due_date,
            principal_component=principal_component, interest_component=interest_component,
            emi_amount=principal_component + interest_component,
        ))
    return created


def deduct_emi(schedule_row: LoanEmiSchedule, run) -> LoanEmiSchedule:
    loan = schedule_row.loan
    schedule_row.status = LoanEmiSchedule.STATUS_DEDUCTED
    schedule_row.deducted_in_run = run
    schedule_row.save(update_fields=['status', 'deducted_in_run'])

    loan.outstanding_balance = max(Decimal('0'), loan.outstanding_balance - schedule_row.principal_component)
    if loan.outstanding_balance == 0:
        loan.status = EmployeeLoan.STATUS_CLOSED
    loan.save(update_fields=['outstanding_balance', 'status', 'updated_at'])
    return schedule_row


def skip_or_defer_emi(schedule_row: LoanEmiSchedule, *, defer: bool = False) -> LoanEmiSchedule:
    schedule_row.status = LoanEmiSchedule.STATUS_DEFERRED if defer else LoanEmiSchedule.STATUS_SKIPPED
    schedule_row.save(update_fields=['status'])
    return schedule_row


@transaction.atomic
def foreclose_loan(loan: EmployeeLoan) -> EmployeeLoan:
    LoanEmiSchedule.objects.filter(loan=loan, status=LoanEmiSchedule.STATUS_PENDING).update(status=LoanEmiSchedule.STATUS_SKIPPED)
    loan.status = EmployeeLoan.STATUS_FORECLOSED
    loan.outstanding_balance = Decimal('0')
    loan.save(update_fields=['status', 'outstanding_balance', 'updated_at'])
    return loan


def outstanding_balance_for_settlement(employee) -> Decimal:
    """Sum of every active loan's outstanding balance for an employee —
    what Task L's final settlement recovers against advances_recovery_amount."""
    from django.db.models import Sum
    return EmployeeLoan.objects.filter(
        employee=employee, status=EmployeeLoan.STATUS_ACTIVE,
    ).aggregate(total=Sum('outstanding_balance'))['total'] or Decimal('0')


# ── Salary advances and payroll recovery ─────────────────────────────────────
SALARY_ADVANCE_CODE = 'SALARY_ADVANCE'


def salary_advance_type() -> LoanType:
    """The interest-free 'Salary advance' loan type, created on first use."""
    return LoanType.objects.get_or_create(code=SALARY_ADVANCE_CODE, defaults=dict(
        name='Salary advance', interest_type=LoanType.INTEREST_NONE, max_tenure_months=60))[0]


class LoanRequestError(ValueError):
    """A loan request that breaks the loan type's limits; the message is shown to the user."""


@transaction.atomic
def create_loan(*, employee, principal: Decimal, disbursement_date, approved_by, loan_type=None,
                tenure_months=None, monthly_installment=None, notes='') -> EmployeeLoan:
    """Record a loan or salary advance and build its EMI schedule. Give either a monthly instalment (interest-free
    only) or a number of months."""
    loan_type = loan_type or salary_advance_type()
    if principal <= 0:
        raise LoanRequestError('The amount must be more than zero.')
    if loan_type.max_amount and principal > loan_type.max_amount:
        raise LoanRequestError(f'{loan_type.name} is limited to {loan_type.max_amount}.')
    if monthly_installment:
        if loan_type.interest_type != LoanType.INTEREST_NONE:
            raise LoanRequestError('A fixed monthly instalment is only for interest-free advances.')
        if monthly_installment <= 0:
            raise LoanRequestError('The monthly instalment must be more than zero.')
        tenure_months = math.ceil(principal / monthly_installment)
    if not tenure_months or tenure_months < 1:
        raise LoanRequestError('Give a monthly instalment or the number of months.')
    if tenure_months > loan_type.max_tenure_months:
        raise LoanRequestError(f'{loan_type.name} must be repaid within {loan_type.max_tenure_months} months.')
    loan = EmployeeLoan.objects.create(
        employee=employee, loan_type=loan_type, principal_amount=principal, tenure_months=tenure_months,
        monthly_installment=monthly_installment or None, disbursement_date=disbursement_date,
        outstanding_balance=principal, approved_by=approved_by, notes=notes or '',
    )
    generate_emi_schedule(loan)
    return loan


def due_emis_for_cycle(employee_ids, cycle) -> dict:
    """employee id -> pending instalments due by the cycle's end that no other open cycle has already taken."""
    rows = (
        LoanEmiSchedule.objects
        .filter(loan__employee_id__in=employee_ids, loan__status=EmployeeLoan.STATUS_ACTIVE,
                status=LoanEmiSchedule.STATUS_PENDING, due_date__lte=cycle.cycle_end)
        .filter(Q(deducted_in_cycle__isnull=True) | Q(deducted_in_cycle=cycle))
        .select_related('loan')
        .order_by('due_date', 'installment_number')
    )
    by_employee: dict = {}
    for row in rows:
        by_employee.setdefault(row.loan.employee_id, []).append(row)
    return by_employee


def reserve_cycle_emis(cycle, employee_ids, rows_by_employee: dict) -> None:
    """Tie the instalments shown on these employees' payslips to the cycle (replacing any earlier processing run)."""
    LoanEmiSchedule.objects.filter(
        deducted_in_cycle=cycle, status=LoanEmiSchedule.STATUS_PENDING, loan__employee_id__in=employee_ids,
    ).update(deducted_in_cycle=None)
    row_ids = [row.id for employee_id in employee_ids for row in rows_by_employee.get(employee_id, [])]
    if row_ids:
        LoanEmiSchedule.objects.filter(id__in=row_ids).update(deducted_in_cycle=cycle)


@transaction.atomic
def settle_cycle_emis(cycle) -> int:
    """The cycle was paid: its reserved instalments are now deducted and the loan balances go down."""
    rows = list(LoanEmiSchedule.objects.select_related('loan').select_for_update()
                .filter(deducted_in_cycle=cycle, status=LoanEmiSchedule.STATUS_PENDING))
    for row in rows:
        deduct_emi(row, run=None)
    return len(rows)


def release_cycle_emis(cycle) -> int:
    """The cycle was cancelled: its instalments go back to waiting for the next cycle."""
    return LoanEmiSchedule.objects.filter(
        deducted_in_cycle=cycle, status=LoanEmiSchedule.STATUS_PENDING,
    ).update(deducted_in_cycle=None)


@transaction.atomic
def postpone_emi(schedule_row: LoanEmiSchedule) -> LoanEmiSchedule:
    """Leave this instalment out of the coming payroll and add the same amount one month after the last instalment,
    so the balance is still fully recovered."""
    loan = schedule_row.loan
    last = LoanEmiSchedule.objects.select_for_update().filter(loan=loan).order_by('-installment_number').first()
    skip_or_defer_emi(schedule_row, defer=True)
    return LoanEmiSchedule.objects.create(
        loan=loan, installment_number=last.installment_number + 1, due_date=last.due_date + relativedelta(months=1),
        principal_component=schedule_row.principal_component, interest_component=schedule_row.interest_component,
        emi_amount=schedule_row.emi_amount,
    )


# ── Employee loan / advance requests ─────────────────────────────────────────
def submit_loan_request(employee, amount: Decimal, reason: str, requested_installment=None):
    from apps.payroll.models import LoanRequest

    if amount <= 0:
        raise LoanRequestError('The amount must be more than zero.')
    if not (reason or '').strip():
        raise LoanRequestError('Say what the loan or advance is for.')
    if requested_installment is not None and (requested_installment <= 0 or requested_installment > amount):
        raise LoanRequestError('The monthly repayment must be more than zero and not more than the amount.')
    if LoanRequest.objects.filter(employee=employee, status=LoanRequest.STATUS_PENDING).exists():
        raise LoanRequestError('You already have a request waiting for a decision.')
    return LoanRequest.objects.create(employee=employee, amount=amount, reason=reason.strip()[:255],
                                      requested_installment=requested_installment)


@transaction.atomic
def approve_loan_request(loan_request, actor, *, monthly_installment: Decimal = None, disbursement_date,
                         note='', loan_type=None, tenure_months=None):
    """Admin approves and sets the EMI: the loan is created and payroll starts recovering it."""
    from django.utils import timezone
    from apps.payroll.models import LoanRequest

    loan_request = LoanRequest.objects.select_for_update().get(pk=loan_request.pk)
    if loan_request.status != LoanRequest.STATUS_PENDING:
        raise LoanRequestError('This request has already been decided.')
    if loan_request.employee_id == actor.pk:
        raise LoanRequestError('You cannot approve your own request.')
    loan = create_loan(
        employee=loan_request.employee, principal=loan_request.amount, disbursement_date=disbursement_date,
        approved_by=actor, loan_type=loan_type, tenure_months=tenure_months,
        monthly_installment=monthly_installment,
        notes=f'Requested by the employee: {loan_request.reason}'[:255],
    )
    loan_request.status = LoanRequest.STATUS_APPROVED
    loan_request.decided_by = actor
    loan_request.decided_at = timezone.now()
    loan_request.decision_note = (note or '').strip()[:255]
    loan_request.loan = loan
    loan_request.save()
    return loan_request


def reject_loan_request(loan_request, actor, note: str):
    from django.utils import timezone
    from apps.payroll.models import LoanRequest

    if loan_request.status != LoanRequest.STATUS_PENDING:
        raise LoanRequestError('This request has already been decided.')
    if not (note or '').strip():
        raise LoanRequestError('Say why the request is declined.')
    loan_request.status = LoanRequest.STATUS_REJECTED
    loan_request.decided_by = actor
    loan_request.decided_at = timezone.now()
    loan_request.decision_note = note.strip()[:255]
    loan_request.save(update_fields=['status', 'decided_by', 'decided_at', 'decision_note', 'updated_at'])
    return loan_request

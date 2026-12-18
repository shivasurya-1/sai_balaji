"""Phase 7B Task F — loans and advances: EMI schedule generation, skip/defer, prepayment, F&F recovery.
Payroll cycles recover due instalments through reserve_cycle_emis / settle_cycle_emis / release_cycle_emis below.
The schedule arithmetic for a running loan is in services_loan_schedule; changes HR makes to one are in services_loan_changes."""
import math
from decimal import ROUND_HALF_UP, Decimal
from dateutil.relativedelta import relativedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanType
from apps.payroll.services_loan_schedule import (
    LoanRequestError, first_due, flat_interest_per_month, instalment_rows, opening_state, rebuild_schedule,
)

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


def _schedule_rows(loan: EmployeeLoan) -> list[tuple[Decimal, Decimal]]:
    """(principal, interest) per month for the loan's agreed terms: a fixed monthly amount, or a number of months."""
    interest_type, annual_rate = loan.interest
    annual_rate = Decimal(annual_rate)
    if loan.monthly_installment:
        if interest_type == LoanType.INTEREST_SIMPLE:
            flat = flat_interest_per_month(loan)
            if loan.monthly_installment <= flat:
                raise LoanRequestError(f'The monthly amount must be more than the monthly interest ({flat}).')
            months = math.ceil(loan.principal_amount / (loan.monthly_installment - flat))
            loan.total_interest = flat * months
        return instalment_rows(loan, opening_state(loan), Decimal(loan.monthly_installment))
    if interest_type == LoanType.INTEREST_NONE:
        return [(p, Decimal('0')) for p in _equal_principal_schedule(loan.principal_amount, loan.tenure_months)]
    if interest_type == LoanType.INTEREST_SIMPLE:
        rows = _simple_interest_schedule(loan.principal_amount, annual_rate, loan.tenure_months)
        loan.total_interest = sum(interest for _principal, interest in rows)
        return rows
    return _reducing_balance_schedule(loan.principal_amount, annual_rate, loan.tenure_months)


@transaction.atomic
def generate_emi_schedule(loan: EmployeeLoan) -> list:
    """Idempotent — clears and regenerates this loan's own schedule rather
    than appending duplicates."""
    LoanEmiSchedule.objects.filter(loan=loan).delete()
    rows = _schedule_rows(loan)
    if loan.total_interest is not None:
        EmployeeLoan.objects.filter(pk=loan.pk).update(total_interest=loan.total_interest)
    start = first_due(loan)
    return [LoanEmiSchedule.objects.create(
        loan=loan, installment_number=i, due_date=start + relativedelta(months=i - 1),
        principal_component=principal, interest_component=interest, emi_amount=principal + interest,
    ) for i, (principal, interest) in enumerate(rows, start=1)]


def deduct_emi(schedule_row: LoanEmiSchedule, run) -> LoanEmiSchedule:
    loan = schedule_row.loan
    schedule_row.status = LoanEmiSchedule.STATUS_DEDUCTED
    schedule_row.deducted_in_run = run
    schedule_row.save(update_fields=['status', 'deducted_in_run'])

    loan.outstanding_balance = max(Decimal('0'), loan.outstanding_balance - schedule_row.principal_component)
    # Interest can still be waiting after the last of the principal (a flat loan repaid faster), so both must be done.
    if loan.outstanding_balance == 0 and not loan.emi_schedule.filter(status=LoanEmiSchedule.STATUS_PENDING).exists():
        loan.status = EmployeeLoan.STATUS_CLOSED
        loan.closed_on = timezone.localdate()
    loan.save(update_fields=['outstanding_balance', 'status', 'closed_on', 'updated_at'])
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
    loan.closed_on = timezone.localdate()
    loan.save(update_fields=['status', 'outstanding_balance', 'closed_on', 'updated_at'])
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


@transaction.atomic
def create_loan(*, employee, principal: Decimal, disbursement_date, approved_by, loan_type=None, tenure_months=None,
                monthly_installment=None, notes='', interest_type=None, interest_rate=None, first_due_date=None,
                repayment_mode=None) -> EmployeeLoan:
    """Record a loan or salary advance. Without a monthly instalment or a number of months it is a flexible loan (no EMI,
    recovered as entered at each payroll run, services_loan_flexible). With them, an EMI schedule is built; interest is the
    loan type's unless agreed otherwise for this loan, and either way it is copied onto the loan."""
    loan_type = loan_type or salary_advance_type()
    if repayment_mode is None:
        repayment_mode = EmployeeLoan.MODE_SCHEDULE if (tenure_months or monthly_installment) else EmployeeLoan.MODE_FLEXIBLE
    if approved_by is not None and approved_by.pk == employee.pk:
        raise LoanRequestError('You cannot record a loan for yourself. Ask another payroll editor.')
    if principal <= 0:
        raise LoanRequestError('The amount must be more than zero.')
    if loan_type.max_amount and principal > loan_type.max_amount:
        raise LoanRequestError(f'{loan_type.name} is limited to {loan_type.max_amount}.')
    if repayment_mode == EmployeeLoan.MODE_FLEXIBLE:
        from apps.payroll.services_loan_flexible import create_flexible_loan
        return create_flexible_loan(employee=employee, loan_type=loan_type, principal=principal,
                                    disbursement_date=disbursement_date, approved_by=approved_by, notes=notes)
    if monthly_installment is not None and monthly_installment <= 0:
        raise LoanRequestError('The monthly instalment must be more than zero.')
    if not monthly_installment and (not tenure_months or tenure_months < 1):
        raise LoanRequestError('Give a monthly instalment or the number of months.')
    if interest_type is None:
        interest_type, interest_rate = loan_type.interest_type, loan_type.interest_rate
    if interest_type not in dict(LoanType.INTEREST_CHOICES):
        raise LoanRequestError('Choose no interest, flat or reducing balance.')
    interest_rate = Decimal(interest_rate or 0) if interest_type != LoanType.INTEREST_NONE else Decimal('0')
    if interest_type != LoanType.INTEREST_NONE and not 0 < interest_rate <= 100:
        raise LoanRequestError('Give a yearly interest rate between 0 and 100.')
    if first_due_date and first_due_date < disbursement_date:
        raise LoanRequestError('Recovery cannot start before the money is given.')
    loan = EmployeeLoan(
        employee=employee, loan_type=loan_type, principal_amount=principal, tenure_months=tenure_months or 1,
        monthly_installment=monthly_installment or None, disbursement_date=disbursement_date, first_due_date=first_due_date,
        interest_type=interest_type, interest_rate=interest_rate,
        outstanding_balance=principal, approved_by=approved_by, notes=notes or '',
    )
    loan.tenure_months = len(_schedule_rows(loan))
    if loan.tenure_months > loan_type.max_tenure_months:
        raise LoanRequestError(f'{loan_type.name} must be repaid within {loan_type.max_tenure_months} months.')
    loan.save()
    generate_emi_schedule(loan)
    return loan


FLEXIBLE = EmployeeLoan.MODE_FLEXIBLE


def due_emis_for_cycle(employee_ids, cycle) -> dict:
    """employee id -> pending instalments due by the cycle's end that no other open cycle has already taken. A flexible
    loan's recovery is taken only on the payroll it was entered for."""
    rows = (
        LoanEmiSchedule.objects
        .filter(loan__employee_id__in=employee_ids, loan__status=EmployeeLoan.STATUS_ACTIVE,
                status=LoanEmiSchedule.STATUS_PENDING, due_date__lte=cycle.cycle_end)
        .filter(Q(deducted_in_cycle=cycle) | Q(deducted_in_cycle__isnull=True, loan__repayment_mode=EmployeeLoan.MODE_SCHEDULE))
        .select_related('loan')
        .order_by('due_date', 'installment_number')
    )
    by_employee: dict = {}
    for row in rows:
        by_employee.setdefault(row.loan.employee_id, []).append(row)
    return by_employee


def reserve_cycle_emis(cycle, employee_ids, rows_by_employee: dict) -> None:
    """Tie the instalments shown on these employees' payslips to the cycle (replacing any earlier processing run). A flexible
    loan's recovery stays with its cycle across recomputes; it is dropped only for an employee no longer on the payroll."""
    row_ids = [row.id for employee_id in employee_ids for row in rows_by_employee.get(employee_id, [])]
    earlier = LoanEmiSchedule.objects.filter(
        deducted_in_cycle=cycle, status=LoanEmiSchedule.STATUS_PENDING, loan__employee_id__in=employee_ids,
    )
    earlier.filter(loan__repayment_mode=FLEXIBLE).exclude(id__in=row_ids).delete()
    earlier.exclude(loan__repayment_mode=FLEXIBLE).update(deducted_in_cycle=None)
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
    """The cycle was cancelled: its instalments go back to waiting for the next cycle. Recoveries entered for flexible loans
    on it are dropped (nothing was recovered; the next payroll gets its own entry)."""
    rows = LoanEmiSchedule.objects.filter(deducted_in_cycle=cycle, status=LoanEmiSchedule.STATUS_PENDING)
    dropped, _ = rows.filter(loan__repayment_mode=FLEXIBLE).delete()
    return dropped + rows.exclude(loan__repayment_mode=FLEXIBLE).update(deducted_in_cycle=None)


@transaction.atomic
def postpone_emi(schedule_row: LoanEmiSchedule) -> LoanEmiSchedule:
    """Leave this instalment out of the coming payroll; the schedule runs on at the end until the balance is recovered.
    Returns the new last instalment."""
    loan = EmployeeLoan.objects.select_for_update().get(pk=schedule_row.loan_id)
    if loan.is_flexible:
        raise LoanRequestError('This loan has no monthly plan. Enter what is recovered in the payroll run instead.')
    skip_or_defer_emi(schedule_row, defer=True)
    rebuild_schedule(loan, after=schedule_row)
    return loan.emi_schedule.order_by('installment_number').last()

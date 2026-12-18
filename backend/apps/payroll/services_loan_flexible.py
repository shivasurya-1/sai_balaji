"""Loans without a fixed EMI (client decision, 17 Dec 2026).

Management agrees a loan in person and Admin records it: employee, type, amount, the day it was given and a note. Nothing
is planned. At each payroll run Admin enters what this month's payslip recovers (₹10,000 one month, ₹5,000 the next,
nothing the month after) in the run's "Earnings & deductions" step.

An entry is stored as one LoanEmiSchedule row tied to the cycle (deducted_in_cycle), so it travels the same road as a
scheduled instalment: the payroll engine puts it on the payslip as "Loan recovery", the cycle being marked paid settles it
and lowers the balance (services_loans.settle_cycle_emis), and cancelling the cycle drops it. Unlike an instalment it is
never carried over to another cycle: it exists only for the payroll it was entered on."""
from decimal import Decimal

from django.db import transaction
from django.db.models import Max, Sum

from apps.payroll.models import EmployeeLoan, EmployeePayslip, LoanEmiSchedule, LoanType, PayrollCycle
from apps.payroll.services_loan_changes import _rs, cycle_lock_reason, refresh_payslip_recovery
from apps.payroll.services_loan_schedule import ZERO, LoanRequestError, money

PENDING = LoanEmiSchedule.STATUS_PENDING


def create_flexible_loan(*, employee, loan_type: LoanType, principal: Decimal, disbursement_date, approved_by,
                         notes: str = '') -> EmployeeLoan:
    """The loan as agreed: no tenure, no instalment, no interest, no schedule. Checks are done by services_loans.create_loan."""
    return EmployeeLoan.objects.create(
        employee=employee, loan_type=loan_type, principal_amount=principal, tenure_months=0, disbursement_date=disbursement_date,
        repayment_mode=EmployeeLoan.MODE_FLEXIBLE, interest_type=LoanType.INTEREST_NONE, interest_rate=ZERO,
        outstanding_balance=principal, approved_by=approved_by, notes=notes or '',
    )


def _entered_elsewhere(loan: EmployeeLoan, cycle: PayrollCycle) -> Decimal:
    """Recoveries entered on other payrolls that are not paid yet: the balance already promised to them."""
    return (LoanEmiSchedule.objects.filter(loan=loan, status=PENDING, deducted_in_cycle__isnull=False)
            .exclude(deducted_in_cycle=cycle).aggregate(total=Sum('emi_amount'))['total'] or ZERO)


def recoverable(loan: EmployeeLoan, cycle: PayrollCycle) -> Decimal:
    """The most this cycle may recover: the balance less what other unpaid payrolls already take."""
    return max(ZERO, loan.outstanding_balance - _entered_elsewhere(loan, cycle))


def recovery_row(loan: EmployeeLoan, cycle: PayrollCycle) -> LoanEmiSchedule | None:
    return LoanEmiSchedule.objects.filter(loan=loan, deducted_in_cycle=cycle, status=PENDING).first()


def _check_can_enter(loan: EmployeeLoan, cycle: PayrollCycle, amount: Decimal) -> None:
    if not loan.is_flexible:
        raise LoanRequestError('This loan has a fixed monthly instalment. Change that instalment instead.')
    if loan.status != EmployeeLoan.STATUS_ACTIVE:
        raise LoanRequestError('This loan is closed.')
    if cycle.status == PayrollCycle.STATUS_CANCELLED:
        raise LoanRequestError('This payroll is cancelled.')
    lock = cycle_lock_reason(cycle)
    if lock:
        raise LoanRequestError(lock)
    if not EmployeePayslip.objects.filter(cycle=cycle, employee_id=loan.employee_id).exists():
        raise LoanRequestError('Compute the salaries of this payroll first. There is no payslip for this employee yet.')
    if amount < 0:
        raise LoanRequestError('The amount cannot be negative.')
    most = recoverable(loan, cycle)
    if amount > most:
        raise LoanRequestError(f'{_rs(amount)} is more than the balance. Only {_rs(most)} is left to recover.')


@transaction.atomic
def set_cycle_recovery(loan: EmployeeLoan, cycle: PayrollCycle, amount) -> tuple[Decimal, Decimal]:
    """Recover `amount` of this loan on this payroll (0: nothing this month). Replaces an earlier entry for the same payroll
    and updates the payslip. Returns (before, after). Refused when it is more than the balance or the net pay."""
    loan = EmployeeLoan.objects.select_for_update().get(pk=loan.pk)
    cycle = PayrollCycle.objects.get(pk=cycle.pk)
    amount = money(amount)
    _check_can_enter(loan, cycle, amount)
    # A recovery whose payroll was deleted has nothing to settle it: it is not owed any more.
    loan.emi_schedule.filter(status=PENDING, deducted_in_cycle__isnull=True).delete()
    row = recovery_row(loan, cycle)
    before = row.emi_amount if row else ZERO
    if amount == before:
        return before, amount
    if amount == 0:
        row.delete()
    elif row is not None:
        row.emi_amount = row.principal_component = amount
        row.save(update_fields=['emi_amount', 'principal_component'])
    else:
        number = (loan.emi_schedule.aggregate(top=Max('installment_number'))['top'] or 0) + 1
        LoanEmiSchedule.objects.create(
            loan=loan, installment_number=number, due_date=cycle.cycle_end, principal_component=amount,
            interest_component=ZERO, emi_amount=amount, deducted_in_cycle=cycle,
        )
    # Puts the new total on the payslip; raises (and undoes all of this) if the net pay would go below zero.
    refresh_payslip_recovery(cycle, loan.employee_id)
    return before, amount


def cycle_recovery_rows(cycle: PayrollCycle, loans) -> list[dict]:
    """Every running flexible loan of an employee on this payroll, with this payroll's recovery and the balance."""
    net = dict(EmployeePayslip.objects.filter(cycle=cycle).values_list('employee_id', 'net_pay'))
    loans = (loans.filter(repayment_mode=EmployeeLoan.MODE_FLEXIBLE, status=EmployeeLoan.STATUS_ACTIVE, employee_id__in=net.keys())
             .select_related('employee', 'loan_type').order_by('employee__full_name', 'disbursement_date'))
    entered = dict(LoanEmiSchedule.objects.filter(deducted_in_cycle=cycle, status=PENDING, loan__in=loans)
                   .values_list('loan_id', 'emi_amount'))
    return [{
        'loan': str(loan.id), 'employee': str(loan.employee_id), 'employee_name': loan.employee.full_name,
        'employee_code': loan.employee.employee_id, 'loan_type_name': loan.loan_type.name,
        'principal_amount': str(loan.principal_amount), 'outstanding_balance': str(loan.outstanding_balance),
        'recoverable': str(recoverable(loan, cycle)), 'amount': f'{entered.get(loan.id, ZERO):.2f}',
        'net_pay': str(net.get(loan.employee_id, '')),
    } for loan in loans]


"""What a change to a running loan would do, before it is saved.

The change is really made, read back, and undone, all inside one database transaction. So the preview can never disagree with
what saving does: same limits, same interest, same rounding."""
from collections.abc import Callable
from decimal import Decimal

from django.db import transaction

from apps.payroll.models import EmployeeLoan, EmployeePayslip, LoanEmiSchedule
from apps.payroll.services_loan_statement import loan_totals

PENDING = LoanEmiSchedule.STATUS_PENDING


def _load(loan_id) -> EmployeeLoan:
    return EmployeeLoan.objects.prefetch_related('emi_schedule', 'payments').get(pk=loan_id)


def _waiting(loan: EmployeeLoan) -> list[LoanEmiSchedule]:
    return sorted((row for row in loan.emi_schedule.all() if row.status == PENDING), key=lambda row: (row.due_date, row.installment_number))


def _position(loan: EmployeeLoan, cycle_id=None) -> dict:
    """Where the loan stands now: what is left, for how long, and the pay left on a calculated payroll."""
    rows, totals = _waiting(loan), loan_totals(loan)
    net_pay = (EmployeePayslip.objects.filter(cycle_id=cycle_id, employee_id=loan.employee_id).values_list('net_pay', flat=True).first()
               if cycle_id else None)
    return {
        'months_left': len(rows), 'last_due_date': rows[-1].due_date.isoformat() if rows else None, 'last_amount': str(rows[-1].emi_amount) if rows else None,
        'left': str(totals['left']), 'principal_left': str(loan.outstanding_balance), 'interest_left': str(sum((row.interest_component for row in rows), Decimal('0.00'))),
        'net_pay': None if net_pay is None else str(net_pay),
    }


def _plan(loan: EmployeeLoan) -> list[dict]:
    """The months still to come, with what is left to repay after each."""
    rows = _waiting(loan)
    left, plan = sum((row.emi_amount for row in rows), Decimal('0.00')), []
    for row in rows:
        left -= row.emi_amount
        plan.append({'due_date': row.due_date.isoformat(), 'amount': str(row.emi_amount), 'principal': str(row.principal_component),
                     'interest': str(row.interest_component), 'left_after': str(left)})
    return plan


def preview_change(loan_id, change: Callable[[], object], *, cycle_id=None) -> dict:
    """{before, after, plan} of `change`. Raises what the change raises (LoanRequestError for a broken rule). Saves nothing."""
    before = _position(_load(loan_id), cycle_id)
    with transaction.atomic():
        change()
        changed = _load(loan_id)
        result = {'before': before, 'after': _position(changed, cycle_id), 'plan': _plan(changed)}
        transaction.set_rollback(True)
    return result

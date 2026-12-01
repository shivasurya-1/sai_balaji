"""Performance pay held back by payroll and released by HR in a later month (see models_performance_hold)."""
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Sum

from apps.payroll.engine.legacy import PERFORMANCE_HOLD_LABEL
from apps.payroll.models import PayrollAdjustment, PerformanceHoldEntry

RELEASE_LABEL = 'Performance pay released'


class HoldReleaseError(ValueError):
    """A release that cannot be done; the message is shown to the user."""


def record_cycle_holds(cycle) -> int:
    """The cycle was paid: every amount its payslips held back becomes a 'held' entry. Safe to call twice."""
    created = 0
    for payslip in cycle.payslips.only('employee_id', 'other_deductions'):
        amount = Decimal(str((payslip.other_deductions or {}).get(PERFORMANCE_HOLD_LABEL) or 0))
        if amount > 0:
            _entry, was_created = PerformanceHoldEntry.objects.get_or_create(
                employee_id=payslip.employee_id, cycle=cycle, defaults=dict(amount=amount))
            created += was_created
    return created


def held_balances(employees):
    """Per employee: total still held and the number of months it covers, for the given employee queryset."""
    return (PerformanceHoldEntry.objects
            .filter(employee__in=employees, status=PerformanceHoldEntry.STATUS_HELD)
            .values('employee_id', 'employee__full_name', 'employee__employee_id')
            .annotate(total=Sum('amount'), months=Count('id'))
            .order_by('employee__full_name'))


@transaction.atomic
def release_holds(employee, month, actor) -> PayrollAdjustment:
    """Pay back everything held for this employee as one addition in `month` (first day of the payroll month)."""
    entries = list(PerformanceHoldEntry.objects.select_for_update()
                   .filter(employee=employee, status=PerformanceHoldEntry.STATUS_HELD))
    if not entries:
        raise HoldReleaseError('Nothing is held for this employee.')
    total = sum((entry.amount for entry in entries), Decimal('0'))
    adjustment = PayrollAdjustment.objects.create(employee=employee, month=month, type=PayrollAdjustment.ADDITION,
                                                  label=RELEASE_LABEL, amount=total, created_by=actor)
    PerformanceHoldEntry.objects.filter(id__in=[entry.id for entry in entries]).update(
        status=PerformanceHoldEntry.STATUS_RELEASED, released_adjustment=adjustment, released_by=actor)
    return adjustment

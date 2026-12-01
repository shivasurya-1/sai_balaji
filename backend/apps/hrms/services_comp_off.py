"""
Phase 6A Task G — comp-off earning, built from scratch (the Explore pass
confirmed: `comp_off` was purely a LEAVE_TYPE_CHOICES code with
`annual_days=0` and no earn/grant logic anywhere — this is genuinely new,
not an extension of an existing mechanism).

Each earned comp-off credit is one `LeaveTransaction` lot
(`txn_type=comp_off_earned`) with its own `expiry_date`. Expiry creates a
matching `comp_off_expired` reversal for any lot whose quantity hasn't
already been offset by one (tracked via `reversal_of`) — a simplification
versus true partial-lot consumption (see PHASE6A_REPORT.md): since
nothing in this pass wires leave-request approval to consume a specific
comp-off lot, a lot is treated as all-or-nothing — either unexpired, or
fully expired.

NOT wired to attendance/overtime automatically in this pass (that
integration point is Phase 6B's attendance engine, per the Phase 6B
prompt's own Task G.1: "feeding the 6A comp-off ledger") — `grant_comp_off()`
is the function such a future caller would invoke; manual/API-triggered
grants work today.
"""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from apps.hrms.models_leave_ledger import LeaveTransaction
from apps.hrms.services_leave_ledger import create_transaction


class CompOffError(Exception):
    pass


def _get_comp_off_type():
    """The comp-off leave type, created on first use (a fresh installation may not have run seed_leave_types)."""
    from apps.hrms.models_leave_ledger import LeaveType
    return LeaveType.objects.get_or_create(code='comp_off', defaults=dict(
        name='Compensatory Off', is_comp_off=True, is_system=True))[0]


def grant_comp_off(employee, *, work_date, hours_worked=None, is_full_day=None,
                    expiry_days=60, reason='', created_by=None) -> LeaveTransaction:
    """Earns a comp-off lot for work done on `work_date` (a weekly off or
    holiday, per the prompt's own examples). Quantity rule (Task G.1's own
    example thresholds): >=8 hours -> 1 full day, >=4 hours -> 0.5 day,
    below that -> rejected. `is_full_day=True` bypasses the hours check
    for a manual full-day grant."""
    if is_full_day:
        quantity = Decimal('1')
    elif hours_worked is not None:
        if hours_worked >= 8:
            quantity = Decimal('1')
        elif hours_worked >= 4:
            quantity = Decimal('0.5')
        else:
            raise CompOffError(f'{hours_worked} hours worked is below the 4-hour minimum for a comp-off credit.')
    else:
        raise CompOffError('Either hours_worked or is_full_day=True must be provided.')

    comp_off_type = _get_comp_off_type()
    return create_transaction(
        employee, comp_off_type, txn_type=LeaveTransaction.TXN_COMP_OFF_EARNED, quantity=quantity,
        effective_date=work_date, expiry_date=work_date + timedelta(days=expiry_days),
        reason=reason or f'Comp-off earned for work on {work_date}.', created_by=created_by,
    )


def _unused_by_lot(employee, comp_off_type) -> dict:
    """lot id -> days of that lot not yet used, using the oldest lots first. Used days are the comp-off leave availed
    (ledger 'availed', less cancellations); a lot already expired keeps what it had used when it expired."""
    from django.db.models import Sum

    usage = LeaveTransaction.objects.filter(
        employee=employee, leave_type=comp_off_type, txn_type__in=LeaveTransaction.USAGE_TYPES,
    ).aggregate(total=Sum('quantity'))['total'] or Decimal('0')
    pool = -usage                      # availed is stored negative
    expired = {
        row.reversal_of_id: -row.quantity
        for row in LeaveTransaction.objects.filter(employee=employee, leave_type=comp_off_type,
                                                   txn_type=LeaveTransaction.TXN_COMP_OFF_EXPIRED)
    }
    unused = {}
    for lot in LeaveTransaction.objects.filter(employee=employee, leave_type=comp_off_type,
                                               txn_type=LeaveTransaction.TXN_COMP_OFF_EARNED).order_by('effective_date', 'created_at'):
        if lot.id in expired:
            pool -= lot.quantity - expired[lot.id]
            unused[lot.id] = Decimal('0')
            continue
        used_here = max(Decimal('0'), min(lot.quantity, pool))
        pool -= used_here
        unused[lot.id] = lot.quantity - used_here
    return unused


def expire_comp_off_lots(as_of=None) -> dict:
    """Scheduler job — every comp-off lot past its expiry date with no expiry entry yet loses what is still UNUSED of it
    (oldest lots are used first). A fully used lot gets a zero-day expiry entry so it is not checked again."""
    from django.utils import timezone

    as_of = as_of or timezone.localdate()
    comp_off_type = _get_comp_off_type()

    expired_lot_ids = set(
        LeaveTransaction.objects.filter(
            txn_type=LeaveTransaction.TXN_COMP_OFF_EXPIRED,
        ).values_list('reversal_of_id', flat=True)
    )
    due_lots = list(LeaveTransaction.objects.filter(
        leave_type=comp_off_type, txn_type=LeaveTransaction.TXN_COMP_OFF_EARNED,
        expiry_date__lt=as_of,
    ).exclude(id__in=expired_lot_ids).select_related('employee'))

    unused_cache = {}
    expired_days = Decimal('0')
    for lot in due_lots:
        if lot.employee_id not in unused_cache:
            unused_cache[lot.employee_id] = _unused_by_lot(lot.employee, comp_off_type)
        remaining = unused_cache[lot.employee_id].get(lot.id, lot.quantity)
        create_transaction(
            lot.employee, comp_off_type, txn_type=LeaveTransaction.TXN_COMP_OFF_EXPIRED,
            quantity=-remaining, effective_date=as_of, leave_year=lot.leave_year,
            reason=f'Comp-off earned {lot.effective_date} expired {lot.expiry_date} ({remaining} unused day(s)).', reversal_of=lot,
        )
        expired_days += remaining
    return {'checked': len(due_lots), 'expired': len(due_lots), 'expired_days': float(expired_days)}


def record_comp_off_used(employee, days, leave_date, year: int, leave_request=None, created_by=None):
    """Comp-off leave was approved: the ledger records the days used (and refreshes the balance from it)."""
    return create_transaction(
        employee, _get_comp_off_type(), txn_type=LeaveTransaction.TXN_AVAILED, quantity=-Decimal(str(days)),
        effective_date=leave_date, leave_year=year, created_by=created_by,
        reason=f'Comp-off leave taken{f" (request {leave_request.pk})" if leave_request else ""}.',
    )

"""
Arrears (or recovery) for a back-dated CTC revision, worked out with the live payroll engine's own month calculation
(engine.legacy._compute_employee_payslip), and paid through the existing PayrollAdjustment path (type ARREAR, or DEDUCTION
for a recovery) in the next payroll month that has not been released yet.

Why only released payslips: the engine pays each month from the employee's *active* salary row, and a new revision
deactivates the old one. A month still in draft therefore picks up the new CTC when Payroll processes it again; only months
already released to employees need arrears.

How one released month is recalculated (all with that month's structure, branch, state rules and the engine's code):
  old_full = month's gross at the CTC that was paid, full month, no loss of pay
  new_full = the same at the corrected CTC
  factor   = gross actually paid / old_full          (the proration the engine applied for a joiner or leaver; at most 1)
  corrected earned = new_full x factor - loss of pay at the corrected rate (same LOP days and working days as paid)
  difference = corrected earned - (gross paid - loss of pay deducted), times the share of the month from the effective date
               (calendar days) when the revision starts mid-month.
Arrears are paid as an earning; like every ARREAR adjustment today, the engine does not recompute PF, ESI, PT or TDS on it
(a known limit of the current engine, listed for the chartered-accountant review). A practising CA signs off this logic.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from types import SimpleNamespace

from django.db import transaction

logger = logging.getLogger(__name__)

ZERO = Decimal('0')
CENT = Decimal('0.01')


def _first_of_next_month(day: date) -> date:
    return (day.replace(day=1) + timedelta(days=32)).replace(day=1)


def _engine_inputs(employee, payslip):
    """The structure components, branch config and state rules the engine would use for this payslip's month."""
    from apps.branch.models import Branch
    from apps.payroll.models import PayrollSettings, StatutoryConfig
    from apps.payroll.engine.legacy import _PF_DEFAULT_CEILING, _PF_DEFAULT_RATE, pf_fallbacks
    from apps.payroll.services_salary_structure import effective_components
    from apps.payroll.services_statutory import resolve_effective_statutory
    cycle = payslip.cycle
    branch = Branch.objects.filter(branch_name=employee.branch).select_related('state', 'payroll_config').first()
    branch_config = getattr(branch, 'payroll_config', None) if branch else None
    statutory = None
    if branch is not None and branch.state_id:
        statutory = resolve_effective_statutory(StatutoryConfig.objects.filter(state=branch.state).first(), cycle.cycle_end)
    settings_row = PayrollSettings.objects.first()
    return SimpleNamespace(
        components=effective_components(payslip.salary_structure, cycle.cycle_start), branch_config=branch_config,
        statutory=statutory, is_metro=bool(branch and branch.is_metro),
        pf_fallback=pf_fallbacks(settings_row) if settings_row else (_PF_DEFAULT_RATE, _PF_DEFAULT_CEILING),
    )


def _config_paid(employee, payslip):
    """The salary row that produced this payslip (its PF/ESI modes and any fixed amounts), or a stand-in with its CTC."""
    from apps.payroll.models import EmployeeSalaryConfig
    row = (EmployeeSalaryConfig.objects.filter(employee=employee, effective_from__lte=payslip.cycle.cycle_end,
                                               annual_ctc=payslip.annual_ctc)
           .order_by('-effective_from', '-created_at').first())
    return row or SimpleNamespace(employee=employee, annual_ctc=payslip.annual_ctc, monthly_ctc=payslip.monthly_ctc, earnings_override={},
                                  pf_mode=None, esi_mode=None, effective_from=payslip.cycle.cycle_start)


def _full_gross(config, payslip, inputs, is_disabled: bool) -> Decimal:
    from apps.payroll.engine.legacy import _compute_employee_payslip
    result = _compute_employee_payslip(
        config, inputs.components, inputs.branch_config, inputs.statutory, [], payslip.salary_structure,
        lop_days=ZERO, total_working_days=payslip.total_working_days or 26, cycle_month=payslip.cycle.cycle_start.month,
        is_metro=inputs.is_metro, deduct_income_tax=False, pf_fallback=inputs.pf_fallback, is_disabled=is_disabled,
    )
    return Decimal(result['gross_earnings'])


def _month_share(effective_from: date, cycle) -> Decimal:
    if effective_from <= cycle.cycle_start:
        return Decimal('1')
    days = (cycle.cycle_end - cycle.cycle_start).days + 1
    return Decimal((cycle.cycle_end - effective_from).days + 1) / Decimal(days)


def _month_difference(employee, payslip, new_ctc: Decimal, effective_from: date) -> dict | None:
    """One released month: what was earned, what the corrected CTC would have earned, and the difference."""
    old_config = _config_paid(employee, payslip)
    new_config = SimpleNamespace(employee=employee, annual_ctc=new_ctc, monthly_ctc=new_ctc / 12, earnings_override={},
                                 pf_mode=getattr(old_config, 'pf_mode', None), esi_mode=getattr(old_config, 'esi_mode', None),
                                 effective_from=effective_from)
    inputs = _engine_inputs(employee, payslip)
    is_disabled = bool(getattr(getattr(employee, 'profile', None), 'is_disabled', False))
    old_full = _full_gross(old_config, payslip, inputs, is_disabled)
    if old_full <= 0:
        return None
    factor = min(Decimal('1'), Decimal(payslip.gross_earnings) / old_full)
    corrected_gross = _full_gross(new_config, payslip, inputs, is_disabled) * factor
    working_days = Decimal(payslip.total_working_days or 0)
    lop_days = Decimal(payslip.lop_days or 0)
    ctc_mode = bool(getattr(payslip.salary_structure, 'ctc_includes_employer_pf', False))
    lop_base = (new_ctc / 12) * factor if ctc_mode else corrected_gross
    corrected_lop = (lop_base / working_days) * lop_days if working_days else ZERO
    paid_earned = Decimal(payslip.gross_earnings) - Decimal(payslip.lop_deduction)
    share = _month_share(effective_from, payslip.cycle)
    difference = ((corrected_gross - corrected_lop) - paid_earned) * share
    return {
        'month': payslip.cycle.cycle_start.isoformat(), 'paid_ctc': str(payslip.annual_ctc),
        'paid_earned': str(paid_earned.quantize(CENT, ROUND_HALF_UP)),
        'corrected_earned': str((paid_earned + difference).quantize(CENT, ROUND_HALF_UP)),
        'share_of_month': str(share.quantize(Decimal('0.0001'), ROUND_HALF_UP)),
        'difference': str(difference.quantize(CENT, ROUND_HALF_UP)),
    }


def revision_arrears(employee, new_annual_ctc, effective_from: date, *, today: date | None = None) -> dict:
    """Preview: the month-by-month difference for every released payslip from `effective_from`, the total, and the payroll
    month it would be paid in. Nothing is saved."""
    from django.utils import timezone

    from apps.payroll.models import EmployeePayslip
    today = today or timezone.localdate()
    new_ctc = Decimal(str(new_annual_ctc))
    released = (EmployeePayslip.objects
                .filter(employee=employee, status__in=EmployeePayslip.RELEASED_STATUSES, cycle__cycle_end__gte=effective_from)
                .select_related('cycle', 'salary_structure').order_by('cycle__cycle_start'))
    months, skipped = [], []
    for payslip in released:
        row = _month_difference(employee, payslip, new_ctc, effective_from) if payslip.salary_structure_id else None
        if row is None:
            skipped.append(payslip.cycle.cycle_start.isoformat())
        else:
            months.append(row)
    total = sum((Decimal(row['difference']) for row in months), ZERO)
    last_paid = (EmployeePayslip.objects.filter(employee=employee, status__in=EmployeePayslip.RELEASED_STATUSES)
                 .order_by('-cycle__cycle_start').values_list('cycle__cycle_start', flat=True).first())
    # The next payroll this person has not been paid in yet: the month after their last released payslip, but never earlier
    # than last month (early in a month, last month's payroll is usually still to run; older months will not run again).
    floor = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    pay_month = max(floor, _first_of_next_month(last_paid)) if last_paid else floor
    return {'months': months, 'not_computed': skipped, 'total': str(total.quantize(CENT, ROUND_HALF_UP)),
            'pay_month': pay_month.isoformat()}


@transaction.atomic
def post_revision_arrears(employee, preview: dict, *, created_by, label: str):
    """Book the previewed total as one adjustment in its payroll month: ARREAR when positive, DEDUCTION (recovery) when
    negative, nothing when zero. Returns the PayrollAdjustment or None."""
    from apps.payroll.models import PayrollAdjustment
    total = Decimal(preview['total'])
    if total == 0:
        return None
    adjustment = PayrollAdjustment.objects.create(
        employee=employee, month=date.fromisoformat(preview['pay_month']),
        type=PayrollAdjustment.ARREAR if total > 0 else PayrollAdjustment.DEDUCTION,
        label=(label if total > 0 else f'{label} (recovery)')[:200], amount=abs(total), created_by=created_by,
    )
    logger.info('Revision arrears %s booked for %s in %s', adjustment.pk, employee.employee_id, preview['pay_month'])
    return adjustment

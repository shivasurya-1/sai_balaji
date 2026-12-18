"""
Phase 7A Task A — extraction only, ZERO behavior change.

Every function here is moved verbatim out of apps/payroll/views/shared.py
(where it used to live alongside the view classes) — same formulas, same
bulk-fetch/cache strategy, same return shapes. apps/payroll/views/shared.py
now imports these names back in and re-exports them (so every existing
`from apps.payroll.views.shared import ...` — including wildcard imports —
keeps working unchanged); nothing outside this file computes a payslip.

This is the baseline Phase 7A Task J's shadow-run parity checking will be
compared against, so nothing here may diverge from the original even in
small ways (formatting, log wording, etc. aside).
"""
from core.access import excluded_from_payroll
import logging
from collections import defaultdict
from datetime import date
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.payroll.models import (
    PayrollCycle,
    EmployeePayslip,
    EmployeeSalaryConfig,
    SalaryStructure,
    SalaryComponent,
    StatutoryConfig,
    PayrollSettings,
    PayrollAdjustment,
    BranchPayrollConfig,
    EmployeeTaxDeclaration,
)
from apps.payroll.services_income_tax import estimate_monthly_tds
from apps.payroll.services_loans import due_emis_for_cycle, reserve_cycle_emis
from apps.accounts.models import User
from apps.attendance.models import AttendanceRecord, AttendanceSettings, AttendanceLateMarkRules
from apps.branch.models import Branch
from apps.payroll.services_salary_structure import effective_components
from apps.payroll.services_pay_periods import financial_year_start, pay_month

logger = logging.getLogger(__name__)


_PF_DEFAULT_RATE = Decimal('12.00')
_PF_DEFAULT_CEILING = Decimal('15000.00')
LOAN_RECOVERY_LABEL = 'Loan / advance recovery'
PERFORMANCE_HOLD_LABEL = 'Performance pay held'
ROUNDING_LABEL = 'Rounding off'


def _is_temporary_worker(salary_config) -> bool:
    """Sai Balaji: temporary workers (Settings > Employee ID categories) never have PF or ESI, whatever their salary set-up says."""
    known = getattr(salary_config, 'is_temporary_worker', None)  # set by the payroll run, so it is looked up once per run
    if known is not None:
        return known
    from apps.accounts.services_employee_id import is_temporary

    employee = getattr(salary_config, 'employee', None)
    return employee is not None and is_temporary(employee)


def _esi_mode(salary_config) -> str:
    if _is_temporary_worker(salary_config):
        return EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE
    return getattr(salary_config, 'esi_mode', EmployeeSalaryConfig.ESI_MODE_STATE) or EmployeeSalaryConfig.ESI_MODE_STATE


def _pf_applies(salary_config, branch_config) -> bool:
    """The employee's PF mode decides; 'branch' (the default) follows the branch's PF settings. Never for a temporary worker."""
    if _is_temporary_worker(salary_config):
        return False
    pf_mode = getattr(salary_config, 'pf_mode', EmployeeSalaryConfig.PF_MODE_BRANCH) or EmployeeSalaryConfig.PF_MODE_BRANCH
    if pf_mode == EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE:
        return False
    if pf_mode in (
        EmployeeSalaryConfig.PF_MODE_CAPPED,
        EmployeeSalaryConfig.PF_MODE_EMPLOYEE_ACTUAL,
        EmployeeSalaryConfig.PF_MODE_BOTH_ACTUAL,
    ):
        return True
    return branch_config.pf_applicable if branch_config is not None else True


def _basic_share_of_gross(components) -> Decimal | None:
    """Basic as a fraction of Gross when the structure sets it as a % of CTC/Gross, else None."""
    for component in components:
        if component.name.lower() == 'basic' and component.calculation_type == SalaryComponent.CALC_PCT_CTC:
            return Decimal(component.value) / 100
    return None


def _whole(amount) -> Decimal:
    """Excel ROUND(x, 0): to the nearest rupee, halves away from zero."""
    return Decimal(amount).quantize(Decimal('1'), rounding=ROUND_HALF_UP)


def _ctc_pay_basis(monthly_ctc, salary_config, branch_config, statutory, pf_fallback, structure, is_disabled=False,
                   components=()) -> Decimal:
    """Fixed Gross for a structure whose CTC includes the employer's contributions (the client's salary sheet):
    CTC = Gross + employer PF + employer ESI (when the structure takes ESI out of the CTC too and the employee is covered).

    Employer PF is 12% of Basic (capped at the PF wage ceiling) and Basic is a share of Gross, so with a 60% Basic:
      ESI-covered (Gross <= 21,000):  Gross = CTC / (1 + 12% x 60% + 3.25%) = CTC / 1.1045
      not covered:                    Gross = CTC / (1 + 12% x 60%)         = CTC / 1.072
      Basic above the ceiling:        Gross = CTC - 12% x 25,000            = CTC - 3,000
    (85% Basic: 1.1345 and 1.102.) Rounded to the rupee, as the sheet does. A structure whose Basic is not a % of Gross
    falls back to the PF wage being the CTC itself."""
    pf_rate = Decimal('0')
    share = _basic_share_of_gross(components)
    ceiling = None
    uncapped = False
    if _pf_applies(salary_config, branch_config):
        pf_mode = getattr(salary_config, 'pf_mode', EmployeeSalaryConfig.PF_MODE_BRANCH) or EmployeeSalaryConfig.PF_MODE_BRANCH
        ceiling = Decimal(branch_config.pf_wage_ceiling if branch_config else pf_fallback[1])
        pf_rate = Decimal(branch_config.pf_employer_rate if branch_config else pf_fallback[0]) / 100
        uncapped = pf_mode == EmployeeSalaryConfig.PF_MODE_BOTH_ACTUAL
    if share is None:
        pf_wage = monthly_ctc if (uncapped or ceiling is None) else min(monthly_ctc, ceiling)
        return _whole(monthly_ctc - pf_wage * pf_rate)

    gross = monthly_ctc / (1 + pf_rate * share)
    if ceiling is not None and not uncapped and gross * share > ceiling:
        gross = monthly_ctc - pf_rate * ceiling
    esi_mode = _esi_mode(salary_config)
    if (getattr(structure, 'employer_esi_in_ctc', False) and esi_mode != EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE
            and statutory and statutory.esi_applicable):
        with_esi = monthly_ctc / (1 + pf_rate * share + Decimal(statutory.esi_employer_rate) / 100)
        if _whole(with_esi) <= _effective_esi_ceiling(statutory, is_disabled):
            gross = with_esi
    return _whole(gross)


def _effective_esi_ceiling(statutory, is_disabled: bool) -> Decimal:
    pwd_ceiling = getattr(statutory, 'esi_pwd_wage_ceiling', None)
    if is_disabled and pwd_ceiling is not None:
        return Decimal(pwd_ceiling)
    return Decimal(statutory.esi_wage_ceiling)


def _round_rupee(amount: Decimal, mode: str) -> Decimal:
    """PayrollSettings rounding: 'nearest' rupee, 'up' to the next rupee, anything else leaves the amount as it is."""
    if mode == PayrollSettings.ROUNDING_NEAREST:
        return amount.quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    if mode == PayrollSettings.ROUNDING_UP:
        return amount.quantize(Decimal('1'), rounding=ROUND_CEILING)
    return amount


def pf_fallbacks(payroll_settings=None) -> tuple:
    """(PF rate %, PF wage ceiling) for a branch without its own PF settings: from PayrollSettings, or the statutory
    defaults above when there is no settings row yet."""
    if payroll_settings is None:
        payroll_settings = PayrollSettings.objects.first()
    if payroll_settings is None:
        return _PF_DEFAULT_RATE, _PF_DEFAULT_CEILING
    return Decimal(payroll_settings.pf_default_rate), Decimal(payroll_settings.pf_default_wage_ceiling)

# Every field the old per-employee update_or_create() used to set — reused
# as bulk_update's field list so re-processing an existing payslip touches
# exactly the same columns as before.
_PAYSLIP_FIELDS = [
    'salary_structure',
    'annual_ctc', 'monthly_ctc', 'basic', 'hra', 'special_allowance', 'other_earnings',
    'other_deductions',
    'reimbursements', 'bonus', 'gross_earnings', 'total_working_days', 'lop_days',
    'lop_deduction', 'pf_wage_base', 'pf_employee', 'pf_employer', 'esi_employee', 'esi_employer',
    'pt_deduction', 'lwf_employee', 'lwf_employer', 'income_tax', 'adjustments_earning',
    'adjustments_deduction', 'total_deductions', 'net_pay', 'status',
]


class PayrollAlreadyProcessing(Exception):
    """Cycle wasn't in STATUS_ATTENDANCE_APPROVED at claim time — either
    already processed, or a concurrent request already claimed it."""


def _esi_contribution_period(for_date: date) -> tuple:
    """
    ESIC's contribution periods are fixed halves of the financial year —
    April to September, and October to March — not calendar months.
    Returns (period_start, period_end) for whichever period `for_date`
    falls in. Used so ESI eligibility can be checked against "was this
    employee covered anywhere earlier in the current period", not just
    the current month in isolation (see _compute_employee_payslip).
    """
    if 4 <= for_date.month <= 9:
        return date(for_date.year, 4, 1), date(for_date.year, 9, 30)
    if for_date.month >= 10:
        return date(for_date.year, 10, 1), date(for_date.year + 1, 3, 31)
    return date(for_date.year - 1, 10, 1), date(for_date.year, 3, 31)


def _lwf_due_this_cycle(statutory, cycle_month) -> bool:
    """Whether the configured LWF amount should be charged in a cycle whose
    payroll month is `cycle_month` (1-12, cycle.cycle_start's month — the
    same "which month is this cycle" convention PayrollAdjustment.month
    already uses elsewhere in this module).

    monthly    -> every cycle.
    annual/halfyearly -> only in the configured due month(s); an empty
    lwf_due_months means "not charged" (Option A — never overcharges while
    a state's due month(s) haven't been configured yet).
    """
    if not statutory or not statutory.lwf_applicable:
        return False
    if statutory.lwf_frequency == StatutoryConfig.LWF_MONTHLY:
        return True
    return cycle_month in (statutory.lwf_due_months or [])


def _compute_employee_payslip(
    salary_config, components, branch_config, statutory, adjustments, structure,
    lop_days=Decimal('0'), total_working_days=26, cycle_month=None,
    esi_covered_earlier_this_period=False, proration_factor=Decimal('1'),
    is_metro=False, tax_regime='new', declared_investments=None, statutory_on_earned_pay=False,
    deduct_income_tax=True, loan_recovery=Decimal('0'), pf_fallback=(_PF_DEFAULT_RATE, _PF_DEFAULT_CEILING),
    performance_hold_percent=Decimal('0'), contribution_rounding='none', net_pay_rounding='none',
    is_disabled=False, employee_gender=None, tax_config=None, section_caps=None,
) -> dict:
    """
    Pure calculation for one employee — byte-identical formulas to the
    original ProcessPayrollView loop body (Phase 2: only extracted into its
    own function so process_payroll_cycle() can call it once per employee
    against pre-fetched/cached inputs instead of querying inline).

    proration_factor: employed_days_in_cycle / total_days_in_cycle for a
    mid-cycle joiner or leaver (1 for a full-cycle employee — the default,
    and the only value this ever took before join/leave-date awareness was
    added). Applied uniformly to every earning component's already-computed
    amount, not threaded into the per-component calculation loop above —
    scaling basic/hra/special_allowance/each other_earnings entry by the
    same factor preserves their relative proportions (a CALC_PCT_BASIC
    component computed against the full basic, then scaled by the same
    factor as that basic, ends up correctly prorated too) while leaving the
    calculation loop itself untouched.

    tax_regime/declared_investments: this employee's real EmployeeTaxDeclaration
    for the cycle's financial year (regime + declared 80C/80D/80CCD1B/HRA
    amounts), resolved by the caller — see apps/payroll/services_income_tax.py
    for the real slab computation this feeds into.
    """
    monthly_ctc = salary_config.monthly_ctc
    # The amount the components split: the CTC itself, or Gross when the structure takes employer PF out of the CTC first.
    ctc_mode = bool(getattr(structure, 'ctc_includes_employer_pf', False))
    pay_basis = (
        _ctc_pay_basis(monthly_ctc, salary_config, branch_config, statutory, pf_fallback, structure, is_disabled=is_disabled,
                       components=components)
        if ctc_mode else monthly_ctc
    )
    basic = Decimal('0')
    da_amount = Decimal('0')
    hra = Decimal('0')
    special_allowance = Decimal('0')
    other_earnings = {}
    other_earnings_total = Decimal('0')
    other_deductions = {}
    other_deductions_total = Decimal('0')
    balance_components = []
    overrides = getattr(salary_config, 'earnings_override', {}) or {}
    old_override_keys = {
        'basic': 'basic',
        'dearness allowance': 'da',
        'da': 'da',
        'hra': 'hra',
        'conveyance allowance': 'conv',
        'medical allowance': 'med',
        'leave travel allowance': 'lta',
    }

    for component in components:
        if component.calculation_type == SalaryComponent.CALC_BALANCE_CTC:
            balance_components.append(component)
            continue
        if component.calculation_type == SalaryComponent.CALC_PCT_CTC:
            amount = pay_basis * component.value / 100
            if ctc_mode:
                amount = _whole(amount)     # the salary sheet holds each fixed component in whole rupees
        elif component.calculation_type == SalaryComponent.CALC_PCT_BASIC:
            amount = basic * component.value / 100
        elif component.calculation_type == SalaryComponent.CALC_PCT_BASIC_DA:
            amount = (basic + da_amount) * component.value / 100
        elif component.calculation_type == SalaryComponent.CALC_METRO_HRA:
            metro_pct = Decimal('50') if is_metro else Decimal('40')
            amount = basic * metro_pct / 100
        else:
            amount = component.value

        name_lower = component.name.lower()
        override_key = component.code if component.code in overrides else old_override_keys.get(name_lower)
        reset_date = getattr(component, 'effective_from', None)
        reset_is_effective = (
            getattr(component, 'reset_override', False)
            and reset_date is not None
            and getattr(salary_config, 'effective_from', date.min) < reset_date
        )
        if override_key and not reset_is_effective and override_key in overrides:
            amount = Decimal(str(overrides[override_key]))

        if component.component_type == SalaryComponent.TYPE_DEDUCTION:
            other_deductions[component.name] = float(amount)
            other_deductions_total += amount
        elif name_lower == 'basic':
            basic = amount
        elif name_lower in ('da', 'dearness allowance'):
            da_amount = amount
            other_earnings[component.name] = float(amount)
            other_earnings_total += amount
        elif name_lower == 'hra':
            hra = amount
        elif name_lower == 'special allowance':
            special_allowance = amount
        else:
            # JSONField can't store Decimal directly — cast to float for storage,
            # but keep the running total in Decimal to avoid binary float noise.
            other_earnings[component.name] = float(amount)
            other_earnings_total += amount

    for component in balance_components:
        amount = max(
            Decimal('0'),
            pay_basis - basic - hra - special_allowance - other_earnings_total,
        )
        if component.component_type == SalaryComponent.TYPE_DEDUCTION:
            other_deductions[component.name] = float(amount)
            other_deductions_total += amount
        elif component.name.lower() == 'special allowance':
            special_allowance = amount
        else:
            other_earnings[component.name] = float(amount)
            other_earnings_total += amount

    if proration_factor != Decimal('1'):
        basic = basic * proration_factor
        hra = hra * proration_factor
        special_allowance = special_allowance * proration_factor
        other_earnings = {name: float(Decimal(str(v)) * proration_factor) for name, v in other_earnings.items()}
        other_earnings_total = other_earnings_total * proration_factor
        other_deductions = {name: float(Decimal(str(v)) * proration_factor) for name, v in other_deductions.items()}
        other_deductions_total = other_deductions_total * proration_factor

    gross = basic + hra + special_allowance + other_earnings_total

    # LOP deduction — lop_days and total_working_days come from actual AttendanceRecord data
    # Loss of pay is a share of Gross: each component is earned as fixed / days x paid days, also when Gross was
    # derived from a CTC (the client's salary sheets).
    # CTC-first structures follow the salary sheet: each component is earned as ROUND(fixed x paid days / days), earned
    # Gross is the sum of those, and loss of pay is whatever that leaves out of the fixed Gross.
    sheet_earned_basic = sheet_earned_gross = None
    if ctc_mode and total_working_days:
        paid_ratio = max(Decimal('0'), Decimal('1') - Decimal(lop_days) / Decimal(total_working_days))
        sheet_earned_basic = _whole(basic * paid_ratio)
        sheet_earned_gross = sheet_earned_basic + _whole(hra * paid_ratio) + _whole(special_allowance * paid_ratio) + sum(
            (_whole(Decimal(str(value)) * paid_ratio) for value in other_earnings.values()), Decimal('0'))
        lop_deduction = gross - sheet_earned_gross
    else:
        lop_deduction = (gross / total_working_days) * lop_days if total_working_days else Decimal('0')
    # statutory_on_earned_pay (PayrollSettings): PF, ESI and PT follow the pay actually earned after loss-of-pay days,
    # as Sai Balaji's salary sheets do; otherwise they are worked out on the full monthly pay (the original behaviour).
    earned_ratio = Decimal('1')
    if statutory_on_earned_pay and total_working_days:
        earned_ratio = max(Decimal('0'), Decimal('1') - Decimal(lop_days) / Decimal(total_working_days))
    earned_gross = sheet_earned_gross if sheet_earned_gross is not None else gross * earned_ratio
    # The sheet rounds PF to the nearest rupee and ESI up to the next rupee (ESIC rule).
    pf_rounding = PayrollSettings.ROUNDING_NEAREST if ctc_mode else contribution_rounding
    esi_rounding = PayrollSettings.ROUNDING_UP if ctc_mode else contribution_rounding

    # PF: use branch config if present, else statutory defaults (12%/12%, Rs.15,000 ceiling)
    pf_mode = getattr(salary_config, 'pf_mode', EmployeeSalaryConfig.PF_MODE_BRANCH) or EmployeeSalaryConfig.PF_MODE_BRANCH
    pf_applicable = _pf_applies(salary_config, branch_config)
    pf_employee = Decimal('0')
    pf_employer = Decimal('0')
    pf_wage_base = Decimal('0')
    if pf_applicable:
        pf_ceiling  = branch_config.pf_wage_ceiling   if branch_config else pf_fallback[1]
        pf_emp_rate = branch_config.pf_employee_rate   if branch_config else pf_fallback[0]
        pf_er_rate  = branch_config.pf_employer_rate   if branch_config else pf_fallback[0]
        pf_wage_basis = (
            branch_config.pf_wage_basis if branch_config else BranchPayrollConfig.PF_WAGE_BASIC_ONLY
        )
        # 'basic_only' (default) preserves this branch's existing behavior.
        # 'basic_plus_allowances' follows the 2019 EPFO ruling (and
        # Razorpay's documented PF calculation): PF wages = Gross - HRA,
        # i.e. every allowance except HRA counts, not just basic. Opt-in
        # per branch via BranchPayrollConfig.pf_wage_basis — see that
        # field's help_text for why this isn't just silently switched over.
        if pf_wage_basis == BranchPayrollConfig.PF_WAGE_BASIC_PLUS_ALLOWANCES:
            uncapped_pf_wage = basic + special_allowance + other_earnings_total
        else:
            uncapped_pf_wage = basic
        if sheet_earned_basic is not None and pf_wage_basis != BranchPayrollConfig.PF_WAGE_BASIC_PLUS_ALLOWANCES:
            uncapped_pf_wage = sheet_earned_basic      # EPS/EPF wage = MIN(earned Basic, ceiling)
        else:
            uncapped_pf_wage = uncapped_pf_wage * earned_ratio
        pf_wage_base = min(uncapped_pf_wage, pf_ceiling)
        # Per-employee option: employee_actual uncaps only the employee share; both_actual uncaps both shares.
        employee_pf_wage = (
            uncapped_pf_wage
            if pf_mode in (EmployeeSalaryConfig.PF_MODE_EMPLOYEE_ACTUAL, EmployeeSalaryConfig.PF_MODE_BOTH_ACTUAL)
            else pf_wage_base
        )
        pf_employee = _round_rupee(employee_pf_wage * pf_emp_rate / 100, pf_rounding)
        # Employer PF is on the PF wage (earned Basic, capped unless both_actual), CTC-first structures included.
        employer_pf_wage = uncapped_pf_wage if pf_mode == EmployeeSalaryConfig.PF_MODE_BOTH_ACTUAL else pf_wage_base
        pf_employer = _round_rupee(employer_pf_wage * pf_er_rate / 100, pf_rounding)

    # ESI, PT, LWF: from the branch's state statutory config
    esi_employee = Decimal('0')
    esi_employer = Decimal('0')
    # Coverage doesn't lapse the instant gross crosses the ceiling in a
    # single month — once ESI-covered, an employee stays covered for the
    # rest of the current contribution period (Apr-Sep / Oct-Mar), per
    # ESIC rules. esi_covered_earlier_this_period is bulk-checked by the
    # caller against prior payslips this period (see _run_payroll_processing).
    esi_mode = _esi_mode(salary_config)
    if esi_mode != EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE and statutory and statutory.esi_applicable and (
        gross <= _effective_esi_ceiling(statutory, is_disabled) or esi_covered_earlier_this_period
    ):
        esi_employer = _round_rupee(earned_gross * statutory.esi_employer_rate / 100, esi_rounding)
        # An employee averaging at or below statutory.esi_daily_wage_exemption_threshold (176 rupees a day unless an admin changed
        # it) is exempt from their OWN share; the employer's share is still due regardless. This is a deliberate asymmetric
        # exemption, not a skip of both sides.
        days_paid = max(Decimal('1'), Decimal(total_working_days) - lop_days)
        daily_wage = earned_gross / days_paid if statutory_on_earned_pay else gross / days_paid
        if daily_wage > statutory.esi_daily_wage_exemption_threshold:
            esi_employee = _round_rupee(earned_gross * statutory.esi_employee_rate / 100, esi_rounding)

    # PT — supports optional month overrides (e.g. Feb Rs.300) and gender slabs while keeping 1-arg mocks working.
    if not statutory:
        pt = Decimal('0')
    elif hasattr(statutory, 'compute_pt_for_cycle'):
        pt = Decimal(str(statutory.compute_pt_for_cycle(earned_gross, cycle_month=cycle_month, gender=employee_gender)))
    else:
        pt = Decimal(str(statutory.compute_pt(earned_gross)))

    # LWF — only charged in the state's configured due cycle(s); see _lwf_due_this_cycle().
    lwf_due = _lwf_due_this_cycle(statutory, cycle_month)
    lwf_employee = statutory.lwf_employee_amount if lwf_due else Decimal('0')
    lwf_employer = statutory.lwf_employer_amount if lwf_due else Decimal('0')

    adj_earning = sum(
        (a.amount for a in adjustments if a.type in (PayrollAdjustment.ADDITION, PayrollAdjustment.ARREAR)),
        Decimal('0'),
    )
    adj_deduction = sum(
        (a.amount for a in adjustments if a.type == PayrollAdjustment.DEDUCTION),
        Decimal('0'),
    )

    income_tax = (
        estimate_monthly_tds(
            gross, tax_regime, declared_investments,
            monthly_basic=basic, monthly_hra=hra,
            tax_config=tax_config, section_caps=section_caps,
        )
        if deduct_income_tax else Decimal('0')
    )

    # Loan and salary-advance instalments due this cycle (services_loans.due_emis_for_cycle), shown as their own line.
    if loan_recovery:
        other_deductions[LOAN_RECOVERY_LABEL] = float(loan_recovery)
        other_deductions_total += loan_recovery
    # Performance pay held back (released in a later month through PerformanceHoldEntry).
    if performance_hold_percent:
        held = _round_rupee(earned_gross * Decimal(performance_hold_percent) / 100, PayrollSettings.ROUNDING_NEAREST)
        if held > 0:
            other_deductions[PERFORMANCE_HOLD_LABEL] = float(held)
            other_deductions_total += held

    total_deductions = (
        lop_deduction + pf_employee + esi_employee + pt + lwf_employee + income_tax
        + other_deductions_total + adj_deduction
    )
    net_pay = gross + adj_earning - total_deductions
    rounded_net = _round_rupee(net_pay, net_pay_rounding)
    if rounded_net != net_pay:
        # The difference is shown on the payslip (negative when net pay was rounded up).
        rounding_off = net_pay - rounded_net
        other_deductions[ROUNDING_LABEL] = float(rounding_off)
        total_deductions += rounding_off
        net_pay = rounded_net

    return {
        'salary_structure':      structure,
        'annual_ctc':            salary_config.annual_ctc,
        'monthly_ctc':           monthly_ctc,
        'basic':                 basic,
        'hra':                   hra,
        'special_allowance':     special_allowance,
        'other_earnings':        other_earnings,
        'other_deductions':      other_deductions,
        'reimbursements':        Decimal('0'),  # populated in wizard reimbursements step
        'bonus':                 Decimal('0'),  # populated in wizard bonuses step
        'gross_earnings':        gross,
        'total_working_days':    total_working_days,
        'lop_days':              lop_days,
        'lop_deduction':         lop_deduction,
        'pf_wage_base':          pf_wage_base,
        'pf_employee':           pf_employee,
        'pf_employer':           pf_employer,
        'esi_employee':          esi_employee,
        'esi_employer':          esi_employer,
        'pt_deduction':          pt,
        'lwf_employee':          lwf_employee,
        'lwf_employer':          lwf_employer,
        'income_tax':            income_tax,
        'adjustments_earning':   adj_earning,
        'adjustments_deduction': adj_deduction,
        'total_deductions':      total_deductions,
        'net_pay':               net_pay,
        'status':                EmployeePayslip.STATUS_DRAFT,
    }


def process_payroll_cycle(cycle: PayrollCycle, selected_employee_codes=None) -> dict:
    """
    Compute and persist payslips for every eligible employee in `cycle`,
    or (optionally) only a selected subset of them — see
    _run_payroll_processing()'s docstring for selected_employee_codes.

    Same formulas/business rules as the original ProcessPayrollView loop —
    only the data-fetching and write strategy changed (Phase 2 performance
    optimization):
      - salary configs / branches / adjustments are fetched in 3 bulk
        queries total instead of up to 3 queries PER employee.
      - salary-structure components and state statutory config are cached
        per distinct structure/state instead of re-queried per employee.
      - payslips are written via one bulk_create + one bulk_update instead
        of one update_or_create call per employee.
      - the cycle is claimed via a single conditional UPDATE (atomic
        compare-and-swap on status) so two concurrent "Process Payroll"
        clicks can't both run the heavy loop — the second fails fast.

    Returns {'created_count': int, 'skipped': list[str]} — same shape
    ProcessPayrollView returned before.

    Raises PayrollAlreadyProcessing if the cycle isn't in
    STATUS_ATTENDANCE_APPROVED at claim time.
    """
    is_reprocess = cycle.status == PayrollCycle.STATUS_PAYSLIPS_GENERATED
    revert_status = (
        PayrollCycle.STATUS_PAYSLIPS_GENERATED
        if is_reprocess
        else PayrollCycle.STATUS_ATTENDANCE_APPROVED
    )

    claimed = PayrollCycle.objects.filter(
        pk=cycle.pk,
        status__in=[PayrollCycle.STATUS_ATTENDANCE_APPROVED, PayrollCycle.STATUS_PAYSLIPS_GENERATED],
    ).update(status=PayrollCycle.STATUS_PROCESSING)
    if not claimed:
        raise PayrollAlreadyProcessing(
            'Cycle is not awaiting processing — it may already be processing or processed.'
        )
    cycle.status = PayrollCycle.STATUS_PROCESSING

    try:
        return _run_payroll_processing(cycle, selected_employee_codes=selected_employee_codes)
    except Exception:
        logger.error('process_payroll_cycle failed for cycle %s — reverting status.', cycle.pk, exc_info=True)
        PayrollCycle.objects.filter(
            pk=cycle.pk, status=PayrollCycle.STATUS_PROCESSING,
        ).update(status=revert_status)
        cycle.status = revert_status
        raise


def _eligible_employees_qs(cycle: PayrollCycle):
    """The exact employee population Process Payroll considers for `cycle`,
    before any optional employee-selection filter and before the
    per-employee salary-config eligibility check (that part still requires
    a bulk fetch, so it stays inside _run_payroll_processing). Shared by
    _run_payroll_processing() and CycleEligibleEmployeesView so the
    "who will this touch" preview the frontend shows can never drift from
    what actually gets processed."""
    # Phase 4 Task B.3 — was .exclude(role__name__in=['system_admin']);
    # payroll-exclusion is now an explicit role attribute.
    active_qs = (
        User.objects.filter(is_active=True)
        .exclude(employee_id='')
        .exclude(excluded_from_payroll())
        # Onboarding employees (not yet logged in / activated) have no
        # business being paid or processed yet — see User.onboarded_q().
        .filter(User.onboarded_q())
    )

    # Mid-cycle leavers: an employee deactivated before this cycle is
    # processed was previously excluded outright by is_active=True above —
    # meaning someone who worked part of the cycle and then left (or was
    # offboarded) got zero payslip for the days they did work, not a
    # prorated one. Included here via a real, grounded signal — they have
    # actual AttendanceRecord rows inside this cycle's date range, proving
    # they were genuinely employed for at least part of it — rather than a
    # dedicated "relieving date" field, which doesn't exist on User today.
    leaver_ids = (
        AttendanceRecord.objects
        .filter(employee__is_active=False, date__range=(cycle.cycle_start, cycle.cycle_end))
        .exclude(employee__employee_id='')
        .exclude(excluded_from_payroll('employee__'))
        .values_list('employee_id', flat=True)
        .distinct()
    )
    leaver_qs = User.objects.filter(id__in=leaver_ids)

    employees_qs = (active_qs | leaver_qs)

    # Joining-date gate (added to the onboarding / bank-data gate above, which is unchanged): nobody joining after the cycle
    # ends is processed, and a blank joining date is never eligible (HR is asked to correct it, see services_lifecycle_status).
    # Joining on the first day or during the cycle stays eligible and is prorated in _run_payroll_processing.
    employees_qs = employees_qs.filter(date_of_joining__lte=cycle.cycle_end)

    # Leaving gate: an approved last working day BEFORE the cycle starts means nothing is owed for this cycle (a last working
    # day inside the cycle stays eligible and is prorated to that day in _run_payroll_processing). Accounts are not deactivated
    # automatically at the last working day, so without this a terminated employee would be paid every month.
    from apps.accounts.services_lifecycle_status import ended_separation_q

    employees_qs = employees_qs.exclude(ended_separation_q(as_of=cycle.cycle_start))

    if cycle.branch:
        # Paid by the branch the person belongs to on the LAST day of the period (a mid-period branch transfer is paid
        # entirely by the new branch). People never transferred fall back to their master branch.
        from apps.accounts.services_branch_transfer import paid_by_branch_q

        employees_qs = employees_qs.filter(paid_by_branch_q(cycle.branch, cycle.cycle_end))

    return employees_qs


def _proration_start(employee, cycle):
    """First day of the cycle this employee is employed. Joining on or before the cycle start means the whole cycle; joining
    mid-cycle means from the joining date; joining AFTER the cycle end gives a start past the end, so the employed window is
    empty and the proration factor is 0 (such people are also filtered out of _eligible_employees_qs)."""
    joined = employee.date_of_joining
    if joined and joined > cycle.cycle_start:
        return joined
    return cycle.cycle_start


def _approved_last_working_days(employee_ids) -> dict:
    """employee id -> the latest approved last working day of the CURRENT employment (one query for everyone in the cycle).
    A separation from before the employee's current joining date (a rehire) is history and is ignored, and a later approved
    separation (an extension) replaces an earlier one."""
    from django.db.models import F, Max

    from apps.hrms.models import SEP_APPROVED, SeparationRequest

    return dict(
        SeparationRequest.objects.filter(
            employee_id__in=employee_ids, status=SEP_APPROVED, proposed_last_working_day__gte=F('employee__date_of_joining'),
        ).values('employee_id').annotate(last_day=Max('proposed_last_working_day')).values_list('employee_id', 'last_day')
    )


def _proration_end(employee, cycle, effective_start, *, last_working_day=None, attendance_dates=()):
    """Last day of the cycle this employee is employed, never past the cycle end:
      * an approved last working day inside the cycle ends the window on that day (the days after are not paid);
      * a deactivated account is bounded by its latest attendance record in the cycle, as before (and falls back to
        effective_start, zero employed days, when it has none);
      * otherwise the whole cycle to its end."""
    effective_end = cycle.cycle_end
    if not employee.is_active:
        effective_end = min(cycle.cycle_end, max(attendance_dates)) if attendance_dates else effective_start
    if last_working_day is not None and last_working_day < effective_end:
        effective_end = last_working_day
    return effective_end


def _proration_windows(employees, cycle, records_by_emp, last_working_day_by_emp) -> tuple[dict, dict]:
    """employee id -> (first day employed, last day employed) in the cycle, and employee id -> fraction of the cycle worked.
    Joining mid-cycle starts the window at the joining date; an approved last working day inside the cycle ends it on that day;
    anyone with an empty window (joined after the cycle, or last day before it) gets 0."""
    total_days_in_cycle = (cycle.cycle_end - cycle.cycle_start).days + 1
    window_by_emp: dict = {}
    factor_by_emp: dict = {}
    for employee in employees:
        effective_start = _proration_start(employee, cycle)
        effective_end = _proration_end(
            employee, cycle, effective_start,
            last_working_day=last_working_day_by_emp.get(employee.id),
            attendance_dates=[d for d, _ in records_by_emp.get(employee.id, [])],
        )
        window_by_emp[employee.id] = (effective_start, effective_end)
        if effective_end < effective_start or total_days_in_cycle <= 0:
            factor_by_emp[employee.id] = Decimal('0')
        else:
            factor_by_emp[employee.id] = Decimal((effective_end - effective_start).days + 1) / Decimal(total_days_in_cycle)
    return window_by_emp, factor_by_emp


def _leave_workdays_in_range(employee, leave_request, start: date, end: date, policy) -> Decimal:
    """Count the leave's chargeable days inside a date window."""
    from core.cache_service import HolidayCacheService, WeeklyOffCacheService

    if start > end:
        return Decimal('0')
    if leave_request.duration != 'full_day':
        return Decimal('0.5') if start <= leave_request.start_date <= end else Decimal('0')

    off_days = WeeklyOffCacheService.get_effective_range(employee, start, end)
    holidays = HolidayCacheService.get_holiday_dates(
        start, end, getattr(employee, 'branch', '') or '',
    )
    count_weekoffs = getattr(policy, 'count_weekoffs_as_leave', False)
    sandwich = getattr(policy, 'sandwich_leave_enabled', False)
    count_holidays = getattr(policy, 'count_holidays_as_leave', False)
    count = 0
    current = start
    from datetime import timedelta

    while current <= end:
        is_off = current.strftime('%A').lower() in off_days[current]
        is_holiday = current in holidays
        if is_holiday and not count_holidays:
            pass
        elif sandwich or not is_off or count_weekoffs:
            count += 1
        current += timedelta(days=1)
    return Decimal(count)


def _approved_leave_lop_by_employee(employee_ids, cycle: PayrollCycle) -> dict:
    """Aggregate approved LWP and approved partial LOP within the cycle."""
    from core.cache_service import LeavePolicyCacheService
    from apps.hrms.models import LeaveRequest, REQ_APPROVED

    requests = LeaveRequest.objects.filter(
        employee_id__in=employee_ids,
        status=REQ_APPROVED,
        start_date__lte=cycle.cycle_end,
        end_date__gte=cycle.cycle_start,
    ).select_related('employee')
    lop_by_employee = defaultdict(Decimal)

    for leave_request in requests:
        requested_lop = (
            Decimal(leave_request.total_days)
            if leave_request.is_lwp
            else Decimal(leave_request.lop_days)
        )
        if requested_lop <= 0:
            continue
        overlap_start = max(leave_request.start_date, cycle.cycle_start)
        overlap_end = min(leave_request.end_date, cycle.cycle_end)
        if overlap_start == leave_request.start_date and overlap_end == leave_request.end_date:
            cycle_lop = requested_lop
        else:
            policy = LeavePolicyCacheService.get(leave_request.leave_type)
            total_days = _leave_workdays_in_range(
                leave_request.employee, leave_request,
                leave_request.start_date, leave_request.end_date, policy,
            )
            overlap_days = _leave_workdays_in_range(
                leave_request.employee, leave_request, overlap_start, overlap_end, policy,
            )
            cycle_lop = (
                requested_lop * overlap_days / total_days
                if total_days > 0 else Decimal('0')
            )
        lop_by_employee[leave_request.employee_id] += cycle_lop

    return lop_by_employee


def _run_payroll_processing(cycle: PayrollCycle, selected_employee_codes=None) -> dict:
    """The actual fetch/compute/write work, split out of process_payroll_cycle()
    only so the claim-revert-on-failure logic above can wrap it cleanly.

    selected_employee_codes: optional collection of `employee_id` code
    strings. None (the default) preserves the original behavior exactly —
    every eligible employee is processed. When provided, it's intersected
    with the same eligible queryset below via a single extra .filter(),
    so it adds no additional queries and can never widen the population
    (an out-of-branch/inactive/system_admin code simply won't match and is
    silently excluded, same as if it had never been selected)."""
    default_structure = SalaryStructure.objects.filter(is_default=True, is_active=True).first()
    payroll_settings = PayrollSettings.objects.first()
    default_working_days = payroll_settings.default_working_days_per_month if payroll_settings else 26
    # No settings row keeps the original behaviour: working-day divisor, statutory on full pay.
    use_calendar_days = bool(payroll_settings and payroll_settings.pay_day_basis == PayrollSettings.DAY_BASIS_CALENDAR)
    statutory_on_earned_pay = bool(payroll_settings and payroll_settings.statutory_on_earned_pay)
    deduct_income_tax = payroll_settings.deduct_income_tax if payroll_settings else True
    pf_fallback = pf_fallbacks(payroll_settings) if payroll_settings else (_PF_DEFAULT_RATE, _PF_DEFAULT_CEILING)
    hold_percent = Decimal(payroll_settings.performance_hold_percent) if payroll_settings else Decimal('0')
    contribution_rounding = payroll_settings.contribution_rounding if payroll_settings else PayrollSettings.ROUNDING_NONE
    net_pay_rounding = payroll_settings.net_pay_rounding if payroll_settings else PayrollSettings.ROUNDING_NONE

    employees_qs = _eligible_employees_qs(cycle).select_related('profile')
    if selected_employee_codes is not None:
        employees_qs = employees_qs.filter(employee_id__in=selected_employee_codes)

    employees = list(employees_qs)
    employee_ids = [e.id for e in employees]

    # ── Bulk fetch: latest active salary config per employee ───────────────
    # (was: EmployeeSalaryConfig.objects.filter(employee=employee, ...).first()
    #  inside the loop — 1 query per employee, plus a hidden extra query per
    #  employee when accessing salary_config.salary_structure without
    #  select_related, now fixed here too.)
    salary_config_by_employee = {}
    for cfg in (
        EmployeeSalaryConfig.objects
        .filter(employee_id__in=employee_ids, is_active=True, effective_from__lte=cycle.cycle_end)
        .select_related('salary_structure')
        .order_by('employee_id', '-effective_from')
    ):
        # First row seen per employee (ordered by -effective_from) is the latest.
        salary_config_by_employee.setdefault(cfg.employee_id, cfg)

    # ── Bulk fetch: every branch referenced by these employees ─────────────
    # (was: Branch.objects.filter(branch_name=employee.branch).first() inside the loop)
    branch_names = {e.branch for e in employees}
    branch_by_name = {
        b.branch_name: b
        for b in Branch.objects.filter(branch_name__in=branch_names)
                                .select_related('state', 'payroll_config__salary_structure')
    }

    # Branch on the period's last day (branch transfers): it decides PT state, metro HRA and the branch structure.
    from apps.accounts.services_branch_transfer import branch_on
    from apps.accounts.models_branch_history import EmployeeBranchHistory

    branch_on_last_day = {}
    moved_ids = set(EmployeeBranchHistory.objects.filter(employee_id__in=employee_ids).values_list('employee_id', flat=True))
    for e in employees:
        if e.id in moved_ids:
            b = cycle.branch if cycle.branch_id else branch_on(e, cycle.cycle_end)
            if b is not None:
                branch_on_last_day[e.id] = Branch.objects.select_related(
                    'state', 'payroll_config__salary_structure').filter(pk=b.pk).first()

    # ── Bulk fetch: this month's one-time adjustments for all employees ────
    # (was: PayrollAdjustment.objects.filter(employee=employee, month=adj_month) inside the loop)
    adj_month = pay_month(cycle)
    adjustments_by_employee = defaultdict(list)
    for adj in PayrollAdjustment.objects.filter(employee_id__in=employee_ids, month=adj_month):
        adjustments_by_employee[adj.employee_id].append(adj)

    # ── Bulk fetch: this cycle's financial-year tax declaration per employee ──
    # India's FY runs Apr-Mar; an employee who never submitted a declaration
    # for this FY gets the same REGIME_NEW / no-declared-investments default
    # EmployeeTaxDeclaration.tax_regime itself defaults to — see
    # services_income_tax.estimate_monthly_tds.
    fy_start = financial_year_start(adj_month)
    tax_declaration_by_employee = {
        d.employee_id: d
        for d in EmployeeTaxDeclaration.objects.filter(
            employee_id__in=employee_ids, financial_year_start=fy_start,
        )
    }

    # ── Load attendance LOP rules from settings ───────────────────────────
    att_settings = (
        AttendanceSettings.objects
        .select_related('late_mark_rules')
        .filter(is_active=True)
        .first()
    )
    late_mark_rules = getattr(att_settings, 'late_mark_rules', None) if att_settings else None
    late_per_lop = (
        late_mark_rules.late_marks_per_lop
        if late_mark_rules and late_mark_rules.late_marks_per_lop > 0
        else 0
    )
    # Each late-mark LOP trigger counts as full day or half day per policy.
    late_lop_unit = Decimal('0')
    if late_per_lop:
        late_lop_unit = (
            Decimal('1')
            if late_mark_rules.lop_deduction_unit == AttendanceLateMarkRules.LOP_UNIT_FULL_DAY
            else Decimal('0.5')
        )

    # ── Bulk fetch: ESI coverage earlier in the current contribution period ──
    period_start, _period_end = _esi_contribution_period(cycle.cycle_start)
    esi_covered_earlier_ids = set(
        EmployeePayslip.objects
        .filter(
            employee_id__in=employee_ids,
            cycle__cycle_start__gte=period_start,
            cycle__cycle_start__lt=cycle.cycle_start,
            esi_employer__gt=0,
        )
        .values_list('employee_id', flat=True)
        .distinct()
    )

    # ── Bulk fetch: daily attendance for LOP calculation ──────────────────
    # Fetched once per employee (not re-queried) and kept as a raw
    # (date, status) list per employee — join/leave-date proration below
    # needs each employee's own record dates twice: once to find a mid-cycle
    # leaver's last actual attendance date (their proxy "employed through"
    # date, since no dedicated relieving-date field exists), and again to
    # aggregate absent/half-day/late/working-days counts bounded to their
    # own employed window within the cycle, not the full cycle every other
    # employee uses.
    _NON_WORKING = {AttendanceRecord.STATUS_WEEKLY_OFF, AttendanceRecord.STATUS_HOLIDAY}
    records_by_emp: dict = defaultdict(list)
    for rec in AttendanceRecord.objects.filter(
        employee_id__in=employee_ids,
        date__range=(cycle.cycle_start, cycle.cycle_end),
    ).only('employee_id', 'status', 'date'):
        records_by_emp[rec.employee_id].append((rec.date, rec.status))
    leave_lop_by_emp = _approved_leave_lop_by_employee(employee_ids, cycle)
    emis_by_emp = due_emis_for_cycle(employee_ids, cycle)

    # ── Join/leave-date proration ──────────────────────────────────────────
    # Previously: a mid-cycle joiner's date_of_joining was never consulted at
    # all — they were paid the full monthly amount regardless of how many
    # days of the cycle they'd actually been employed for. A mid-cycle
    # leaver was excluded entirely by _eligible_employees_qs's is_active
    # filter (now widened above) and so got zero payslip for days they did
    # work. Both are fixed here via the same mechanism: prorate every
    # earning component by employed_days_in_cycle / total_days_in_cycle,
    # and bound the LOP/working-days calculation to that same window.
    window_by_emp, proration_factor_by_emp = _proration_windows(
        employees, cycle, records_by_emp, _approved_last_working_days(employee_ids),
    )

    absent_count_by_emp:   dict = defaultdict(int)
    half_day_count_by_emp: dict = defaultdict(int)
    late_count_by_emp:     dict = defaultdict(int)
    working_days_by_emp:   dict = defaultdict(int)

    for employee in employees:
        eff_start, eff_end = window_by_emp[employee.id]
        for rec_date, rec_status in records_by_emp.get(employee.id, []):
            if not (eff_start <= rec_date <= eff_end):
                continue
            if rec_status not in _NON_WORKING:
                working_days_by_emp[employee.id] += 1
            if rec_status == AttendanceRecord.STATUS_ABSENT:
                absent_count_by_emp[employee.id] += 1
            elif rec_status == AttendanceRecord.STATUS_HALF_DAY:
                half_day_count_by_emp[employee.id] += 1
            elif rec_status == AttendanceRecord.STATUS_LATE:
                late_count_by_emp[employee.id] += 1

    # ── Per-distinct-structure / per-distinct-state caches ──────────────────
    # (was: structure.components.filter(...) and StatutoryConfig.objects.filter(...)
    #  re-run for every employee even when many employees share a structure/state)
    components_cache: dict = {}
    statutory_cache: dict = {}

    def _components_for(structure):
        cache_key = (structure.id, cycle.cycle_start)
        if cache_key not in components_cache:
            components_cache[cache_key] = effective_components(structure, cycle.cycle_start)
        return components_cache[cache_key]

    def _statutory_for(state):
        if state is None:
            return None
        if state.id not in statutory_cache:
            from apps.payroll.services_statutory import resolve_effective_statutory
            base = StatutoryConfig.objects.filter(state=state).first()
            statutory_cache[state.id] = resolve_effective_statutory(base, cycle.cycle_end)
        return statutory_cache[state.id]

    from apps.payroll.services_income_tax import load_active_section_caps, load_tax_config_for_fy
    tax_config_by_regime = {
        EmployeeTaxDeclaration.REGIME_NEW: load_tax_config_for_fy(EmployeeTaxDeclaration.REGIME_NEW, fy_start),
        EmployeeTaxDeclaration.REGIME_OLD: load_tax_config_for_fy(EmployeeTaxDeclaration.REGIME_OLD, fy_start),
    } if deduct_income_tax else {}
    section_caps = load_active_section_caps() if deduct_income_tax else None

    computed = {}   # employee_id -> payslip fields dict
    skipped = []

    from apps.accounts.models_employee_id import CATEGORY_TEMPORARY, EmployeeIdScheme
    id_scheme = EmployeeIdScheme.current()
    for employee in employees:
        salary_config = salary_config_by_employee.get(employee.id)
        if salary_config is None:
            skipped.append(employee.full_name)
            continue
        salary_config.is_temporary_worker = id_scheme.category_for(employee.employee_type) == CATEGORY_TEMPORARY

        branch_obj = branch_on_last_day.get(employee.id) or branch_by_name.get(employee.branch)
        branch_config = getattr(branch_obj, 'payroll_config', None) if branch_obj else None

        # Resolve structure: employee override -> branch -> default
        structure = salary_config.salary_structure
        if structure is None and branch_config and branch_config.salary_structure:
            structure = branch_config.salary_structure
        if structure is None:
            structure = default_structure
        if structure is None:
            skipped.append(f'{employee.full_name} (no structure)')
            continue

        components = _components_for(structure)
        statutory = _statutory_for(branch_obj.state) if branch_obj else None
        adjustments = adjustments_by_employee.get(employee.id, [])

        absent_days  = Decimal(absent_count_by_emp.get(employee.id, 0))
        half_days    = Decimal(half_day_count_by_emp.get(employee.id, 0))
        late_count   = late_count_by_emp.get(employee.id, 0)
        # Late marks → LOP per the configured policy threshold (0 if late-mark LOP is disabled)
        late_lop     = (Decimal(late_count // late_per_lop) * late_lop_unit) if late_per_lop else Decimal('0')
        emp_lop      = (
            absent_days + (half_days * Decimal('0.5')) + late_lop
            + leave_lop_by_emp.get(employee.id, Decimal('0'))
        )
        if use_calendar_days:
            # Every day of the employee's own window in the period counts, weekly offs and holidays included.
            eff_start, eff_end = window_by_emp[employee.id]
            emp_working_days = max(0, (eff_end - eff_start).days + 1)
        else:
            # Use actual working days from attendance records; fall back to settings default if no records
            emp_working_days = working_days_by_emp.get(employee.id) or default_working_days
        tax_declaration = tax_declaration_by_employee.get(employee.id)
        profile = getattr(employee, 'profile', None)
        computed[employee.id] = _compute_employee_payslip(
            salary_config, components, branch_config, statutory, adjustments, structure,
            lop_days=emp_lop,
            total_working_days=emp_working_days,
            cycle_month=adj_month.month,
            esi_covered_earlier_this_period=employee.id in esi_covered_earlier_ids,
            proration_factor=proration_factor_by_emp.get(employee.id, Decimal('1')),
            is_metro=branch_obj.is_metro if branch_obj else False,
            tax_regime=tax_declaration.tax_regime if tax_declaration else EmployeeTaxDeclaration.REGIME_NEW,
            declared_investments=tax_declaration.declared_investments if tax_declaration else None,
            statutory_on_earned_pay=statutory_on_earned_pay,
            deduct_income_tax=deduct_income_tax,
            loan_recovery=sum((row.emi_amount for row in emis_by_emp.get(employee.id, [])), Decimal('0')),
            pf_fallback=pf_fallback,
            performance_hold_percent=hold_percent if getattr(salary_config, 'performance_hold', False) else Decimal('0'),
            contribution_rounding=contribution_rounding, net_pay_rounding=net_pay_rounding,
            is_disabled=bool(getattr(profile, 'is_disabled', False)),
            employee_gender=getattr(profile, 'gender', None) if profile else None,
            tax_config=tax_config_by_regime.get(
                tax_declaration.tax_regime if tax_declaration else EmployeeTaxDeclaration.REGIME_NEW
            ),
            section_caps=section_caps,
        )

    # ── Write phase: bulk_create + bulk_update instead of update_or_create per employee ──
    with transaction.atomic():
        existing_by_employee = {
            p.employee_id: p
            for p in EmployeePayslip.objects.filter(cycle=cycle, employee_id__in=list(computed.keys()))
        }

        to_create = []
        to_update = []
        for employee_id, fields in computed.items():
            existing = existing_by_employee.get(employee_id)
            if existing is not None:
                for field, value in fields.items():
                    setattr(existing, field, value)
                to_update.append(existing)
            else:
                to_create.append(EmployeePayslip(cycle=cycle, employee_id=employee_id, **fields))

        if to_create:
            EmployeePayslip.objects.bulk_create(to_create, batch_size=500)
        if to_update:
            EmployeePayslip.objects.bulk_update(to_update, _PAYSLIP_FIELDS, batch_size=500)
        reserve_cycle_emis(cycle, employee_ids, {k: rows for k, rows in emis_by_emp.items() if k in computed})

        cycle.status = PayrollCycle.STATUS_PAYSLIPS_GENERATED
        cycle.save(update_fields=['status', 'updated_at'])

    return {'created_count': len(computed), 'skipped': skipped}


__all__ = [
    'PayrollAlreadyProcessing',
    '_PF_DEFAULT_RATE',
    '_PF_DEFAULT_CEILING',
    'pf_fallbacks',
    '_PAYSLIP_FIELDS',
    '_esi_contribution_period',
    '_lwf_due_this_cycle',
    '_compute_employee_payslip',
    'process_payroll_cycle',
    '_eligible_employees_qs',
    '_run_payroll_processing',
]

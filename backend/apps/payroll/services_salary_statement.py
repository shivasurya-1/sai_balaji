"""Monthly salary statement rows, in the layout of the client's own salary sheet ("Statement With Deductions").

One row per payslip of a cycle, keyed by the sheet's column letter (see services_salary_statement_xlsx for the headers).
Every figure comes from the computed payslip; where the sheet derives a value (earned components, Current Month CTC,
Net Payable) it is worked out here with the sheet's own formula, so HR can check the run against the sheet they know.

What the payslip keeps and how it lines up with the sheet:
  - basic / hra / special_allowance / other_earnings hold the FIXED monthly components (sheet columns S-V);
    earned = ROUND(fixed x paid days / days in the period) per component (W-Z), as the sheet and the pay engine do.
  - Earning Salary (AA) is the payslip's own earned gross (fixed gross less loss of pay), so it never disagrees with
    the payslip; on monthly-CTC structures it equals SUM(W:Z) exactly.
  - Anything the payslip deducts that the sheet has no column for (LWF, one-time deduction adjustments, structure
    deduction components, rounding off) goes into the extra column AQ and is included in AG, so that
    Net Payable (AM) = AA - AG + AH - AK is exactly the payslip's net pay.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from apps.payroll.engine.legacy import LOAN_RECOVERY_LABEL, PERFORMANCE_HOLD_LABEL, ROUNDING_LABEL, _whole
from apps.payroll.models import EmployeeLoan, EmployeePayslip, EmployeeSalaryConfig, PayrollCycle

logger = logging.getLogger(__name__)

_ZERO = Decimal('0')
DEFAULT_SECTION = 'EMPLOYEES'
# Row key (not a sheet column) carrying the days in the employee's pay period.
DAYS_KEY = 'days_in_period'
# Number of yearly CTC columns before the current one (sheet columns I-M, then N for the pay year).
PAST_CTC_YEARS = 5
_ACTUAL_PF_MODES = (EmployeeSalaryConfig.PF_MODE_EMPLOYEE_ACTUAL, EmployeeSalaryConfig.PF_MODE_BOTH_ACTUAL)
_LOAN_BALANCE_STATUSES = (PayrollCycle.STATUS_PAYSLIPS_GENERATED, PayrollCycle.STATUS_QUERY_WINDOW_OPEN)


@dataclass
class StatementSection:
    title: str
    rows: list[dict] = field(default_factory=list)


def _money(value) -> Decimal:
    return Decimal(str(value or 0))


def _is_loan_line(label: str) -> bool:
    lowered = label.lower()
    return label == LOAN_RECOVERY_LABEL or 'loan' in lowered or 'advance' in lowered


def _split_allowances(payslip: EmployeePayslip) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Fixed (Basic + DA, HRA, Allowances, Other Allowances), the sheet's four salary columns."""
    basic_da = _money(payslip.basic)
    allowances = _money(payslip.special_allowance)
    other_allowances = _ZERO
    for name, value in (payslip.other_earnings or {}).items():
        lowered = name.lower()
        if lowered in ('da', 'dearness allowance'):
            basic_da += _money(value)
        elif 'other' in lowered:
            other_allowances += _money(value)
        else:
            allowances += _money(value)
    return basic_da, _money(payslip.hra), allowances, other_allowances


def _paid_ratio(payslip: EmployeePayslip) -> tuple[Decimal, Decimal]:
    total_days = Decimal(payslip.total_working_days or 0)
    paid_days = max(_ZERO, total_days - _money(payslip.lop_days))
    return paid_days, (paid_days / total_days if total_days else Decimal('1'))


def _configs_by_employee(employee_ids, cycle_end: date) -> dict:
    """employee id -> salary records up to the cycle end, newest first (the run uses the newest active one)."""
    configs: dict = {}
    for config in (EmployeeSalaryConfig.objects.filter(employee_id__in=employee_ids, effective_from__lte=cycle_end)
                   .order_by('employee_id', '-effective_from', '-created_at')):
        configs.setdefault(config.employee_id, []).append(config)
    return configs


def _current_config(configs: list):
    return next((config for config in configs if config.is_active), configs[0] if configs else None)


def _monthly_ctc_in_year(configs: list, year: int):
    """Monthly CTC of the salary record in force at the end of `year`, or None when there was none yet."""
    year_end = date(year, 12, 31)
    config = next((config for config in configs if config.effective_from <= year_end), None)
    return _whole(config.annual_ctc / 12) if config else None


def _loan_balances(employee_ids, cycle: PayrollCycle) -> dict:
    """employee id -> outstanding loan/advance balance before this month's recovery. Only known while the run is not
    yet paid (paying it brings the balances down), so a paid run leaves these columns blank."""
    if cycle.status not in _LOAN_BALANCE_STATUSES:
        return {}
    balances: dict = {}
    for loan in EmployeeLoan.objects.filter(employee_id__in=employee_ids, status=EmployeeLoan.STATUS_ACTIVE,
                                            disbursement_date__lte=cycle.cycle_end):
        balances[loan.employee_id] = balances.get(loan.employee_id, _ZERO) + _money(loan.outstanding_balance)
    return balances


def _deduction_parts(payslip: EmployeePayslip) -> tuple[Decimal, Decimal]:
    """(performance pay held, loan / advance recovery) out of the payslip's other deductions."""
    held = loan = _ZERO
    for label, value in (payslip.other_deductions or {}).items():
        if label == PERFORMANCE_HOLD_LABEL:
            held += _money(value)
        elif label != ROUNDING_LABEL and _is_loan_line(label):
            loan += _money(value)
    return held, loan


def _identity_columns(payslip: EmployeePayslip, config) -> dict:
    employee = payslip.employee
    profile = getattr(employee, 'profile', None)
    pf_mode = getattr(config, 'pf_mode', '') if config else ''
    return {
        'B': employee.full_name or '',
        'C': 'Y' if pf_mode in _ACTUAL_PF_MODES else 'N',
        'D': 'Y' if config and config.performance_hold else 'N',
        'E': employee.employee_id or '',
        'F': (profile.uan_number if profile else '') or '',
        'G': (profile.esi_number if profile else '') or '',
        'H': employee.date_of_joining,
    }


def _pay_columns(payslip: EmployeePayslip, loan_balance) -> dict:
    fixed = _split_allowances(payslip)
    paid_days, ratio = _paid_ratio(payslip)
    earned = [_whole(amount * ratio) for amount in fixed]
    earned_gross = sum(fixed, _ZERO) - _money(payslip.lop_deduction)
    extra_earnings = _money(payslip.adjustments_earning) + _money(payslip.bonus) + _money(payslip.reimbursements)
    held, loan = _deduction_parts(payslip)
    statutory = [_money(payslip.pf_employee), _money(payslip.esi_employee), _money(payslip.pt_deduction),
                 _money(payslip.income_tax), held]
    net_pay = _money(payslip.net_pay)
    # Whatever else the payslip took off (LWF, deduction adjustments, other lines, rounding), so AM = net pay.
    other = earned_gross + extra_earnings - sum(statutory, _ZERO) - loan - net_pay
    total_deductions = sum(statutory, _ZERO) + other
    pf_employer, esi_employer = _money(payslip.pf_employer), _money(payslip.esi_employer)
    columns = {
        'O': _money(payslip.pf_wage_base), 'P': pf_employer, 'Q': esi_employer,
        'R': sum(fixed, _ZERO), 'S': fixed[0], 'T': fixed[1], 'U': fixed[2], 'V': fixed[3],
        'W': earned[0], 'X': earned[1], 'Y': earned[2], 'Z': earned[3], 'AA': earned_gross,
        'AB': statutory[0], 'AC': statutory[1], 'AD': statutory[2], 'AE': statutory[3], 'AF': held,
        'AG': total_deductions, 'AH': extra_earnings, 'AI': earned_gross - total_deductions + extra_earnings,
        'AK': loan, 'AM': net_pay, 'AN': pf_employer + esi_employer + earned_gross + extra_earnings,
        'AO': _money(payslip.monthly_ctc), 'AP': paid_days, 'AQ': other,
    }
    if loan_balance is not None:
        columns['AJ'] = loan_balance
        columns['AL'] = loan_balance - loan
    return columns


def ctc_years(cycle: PayrollCycle) -> list[int]:
    """The years of the yearly CTC columns (sheet I-N): the pay year and the five before it."""
    year = cycle.cycle_end.year
    return list(range(year - PAST_CTC_YEARS, year + 1))


def statement_sections(cycle: PayrollCycle) -> list[StatementSection]:
    """The cycle's payslips as sheet rows, grouped by department like the sheet's sections, ordered by employee code."""
    payslips = list(EmployeePayslip.objects.filter(cycle=cycle)
                    .select_related('employee', 'employee__profile')
                    .order_by('employee__department', 'employee__employee_id', 'employee__full_name'))
    employee_ids = [payslip.employee_id for payslip in payslips]
    configs = _configs_by_employee(employee_ids, cycle.cycle_end)
    balances = _loan_balances(employee_ids, cycle)
    years = ctc_years(cycle)
    sections: dict[str, StatementSection] = {}
    for payslip in payslips:
        employee_configs = configs.get(payslip.employee_id, [])
        row = _identity_columns(payslip, _current_config(employee_configs))
        for letter, year in zip(('I', 'J', 'K', 'L', 'M'), years[:-1]):
            row[letter] = _monthly_ctc_in_year(employee_configs, year)
        row['N'] = _money(payslip.monthly_ctc)
        shows_balance = cycle.status in _LOAN_BALANCE_STATUSES
        row.update(_pay_columns(payslip, balances.get(payslip.employee_id, _ZERO) if shows_balance else None))
        row[DAYS_KEY] = int(payslip.total_working_days or 0)
        title = (payslip.employee.department or '').strip().upper() or DEFAULT_SECTION
        sections.setdefault(title, StatementSection(title)).rows.append(row)
    return list(sections.values())


def working_days(sections: list[StatementSection]) -> int:
    """Days in the pay period (the sheet's TOTAL WORKING DAYS IN THIS MONTH): the largest any payslip counted."""
    return max((row[DAYS_KEY] for section in sections for row in section.rows), default=0)

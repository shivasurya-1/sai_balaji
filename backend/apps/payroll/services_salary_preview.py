"""Full-month salary preview from the REAL payroll engine.

The Basic pay dialog, the Hire wizard's pay step and Salary Setup all show what one full month (no loss of pay) of a
monthly CTC pays. The figures come from apps.payroll.engine.legacy._compute_employee_payslip with the same branch PF
settings, state statutory rules and payroll settings a payroll run uses, so the preview always equals the payslip.

Income tax is left out: it depends on the employee's yearly tax declaration, not on the salary set-up.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from apps.payroll.engine.legacy import _PF_DEFAULT_CEILING, _PF_DEFAULT_RATE, _compute_employee_payslip, pf_fallbacks
from apps.payroll.models import EmployeeSalaryConfig, PayrollSettings, SalaryStructure, StatutoryConfig
from apps.payroll.services_salary_structure import effective_components

PREVIEW_DAYS = 30


def resolve_preview_structure(structure, employee, branch_config):
    """The structure a saved salary would use: the one chosen, else the employee's designation/branch/default
    (exactly what Salary Setup's save assigns), else the branch's, else the company default."""
    if structure is not None:
        return structure
    if employee is not None:
        from apps.payroll.views.employee_salary import _resolve_structure_for_employee
        structure_id = _resolve_structure_for_employee(employee)
        if structure_id:
            return SalaryStructure.objects.filter(pk=structure_id).first()
    if branch_config is not None and branch_config.salary_structure_id:
        return branch_config.salary_structure
    return SalaryStructure.objects.filter(is_default=True, is_active=True).first()


def _is_temporary(employee, employment_type: str) -> bool:
    from apps.accounts.models_employee_id import CATEGORY_TEMPORARY, EmployeeIdScheme
    kind = employment_type or (getattr(employee, 'employee_type', '') if employee is not None else '')
    return bool(kind) and EmployeeIdScheme.current().category_for(kind) == CATEGORY_TEMPORARY


def _statutory_for(branch, as_of: date):
    if branch is None:
        return None
    from apps.payroll.services_statutory import resolve_effective_statutory
    return resolve_effective_statutory(StatutoryConfig.objects.filter(state=branch.state).first(), as_of)


def _money(value) -> float:
    return float(Decimal(str(value)).quantize(Decimal('0.01')))


def preview_full_month(*, monthly_ctc: Decimal, structure, branch, employee=None, pf_mode=EmployeeSalaryConfig.PF_MODE_BRANCH,
                       esi_mode=EmployeeSalaryConfig.ESI_MODE_STATE, performance_hold=False, employment_type='',
                       as_of: date | None = None) -> dict:
    """One full month of pay for this salary set-up, as a payroll run would compute it. Raises ValueError when no
    salary structure applies (the run would skip the employee too)."""
    as_of = as_of or date.today()
    branch_config = getattr(branch, 'payroll_config', None) if branch is not None else None
    structure = resolve_preview_structure(structure, employee, branch_config)
    if structure is None:
        raise ValueError('No salary structure applies. Choose one, or set a default in Payroll Configuration.')

    settings = PayrollSettings.objects.first()
    profile = getattr(employee, 'profile', None) if employee is not None else None
    config = SimpleNamespace(
        monthly_ctc=monthly_ctc, annual_ctc=monthly_ctc * 12, pf_mode=pf_mode, esi_mode=esi_mode,
        earnings_override={}, effective_from=as_of, is_temporary_worker=_is_temporary(employee, employment_type),
    )
    result = _compute_employee_payslip(
        config, effective_components(structure, as_of), branch_config, _statutory_for(branch, as_of), [], structure,
        lop_days=Decimal('0'), total_working_days=PREVIEW_DAYS, cycle_month=as_of.month,
        is_metro=bool(getattr(branch, 'is_metro', False)),
        statutory_on_earned_pay=bool(settings and settings.statutory_on_earned_pay), deduct_income_tax=False,
        pf_fallback=pf_fallbacks(settings) if settings else (_PF_DEFAULT_RATE, _PF_DEFAULT_CEILING),
        performance_hold_percent=Decimal(settings.performance_hold_percent) if (settings and performance_hold) else Decimal('0'),
        contribution_rounding=settings.contribution_rounding if settings else PayrollSettings.ROUNDING_NONE,
        net_pay_rounding=settings.net_pay_rounding if settings else PayrollSettings.ROUNDING_NONE,
        is_disabled=bool(getattr(profile, 'is_disabled', False)), employee_gender=getattr(profile, 'gender', None),
    )
    return _preview_payload(result, structure, monthly_ctc)


def _preview_payload(result: dict, structure, monthly_ctc: Decimal) -> dict:
    components = [{'name': 'Basic', 'amount': _money(result['basic'])}]
    if result['hra']:
        components.append({'name': 'HRA', 'amount': _money(result['hra'])})
    if result['special_allowance']:
        components.append({'name': 'Special Allowance', 'amount': _money(result['special_allowance'])})
    components += [{'name': name, 'amount': _money(amount)} for name, amount in result['other_earnings'].items()]
    return {
        'monthly_ctc': _money(monthly_ctc),
        'annual_ctc': _money(monthly_ctc * 12),
        'salary_structure': str(structure.id),
        'structure_name': structure.name,
        'gross': _money(result['gross_earnings']),
        'basic': _money(result['basic']),
        'components': components,
        'employer_pf': _money(result['pf_employer']),
        'employer_esi': _money(result['esi_employer']),
        'employee_pf': _money(result['pf_employee']),
        'employee_esi': _money(result['esi_employee']),
        'pt': _money(result['pt_deduction']),
        'lwf': _money(result['lwf_employee']),
        'other_deductions': {name: _money(amount) for name, amount in result['other_deductions'].items()},
        'total_deductions': _money(result['total_deductions']),
        'net_pay': _money(result['net_pay']),
    }

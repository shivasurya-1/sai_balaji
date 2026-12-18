"""
Clean, fail-proof Excel/CSV import services for:
  1. Bulk Employee Salary / CTC Setup (creates EmployeeSalaryConfig rows)
  2. Monthly / Prior Payroll Sheet Import into a draft/editable PayrollCycle

Both flows support dry-run preview (?dry_run=1) with zero DB writes and atomic
commit so broken spreadsheets never leave half-imported data behind.
"""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.payroll.models import (
    EmployeePayslip,
    EmployeeSalaryConfig,
    PayrollCycle,
    SalaryStructure,
)
from apps.payroll.services_payroll_import_io import (
    parse_date as _parse_date,
    parse_decimal as _parse_decimal,
    read_tabular_rows,
    styled_workbook as _styled_workbook,
)
from apps.payroll.views.employee_salary import _resolve_structure_for_employee
from apps.payroll.views.shared import _is_admin

User = get_user_model()
_ZERO = Decimal('0')
_TWO_DP = Decimal('0.01')
_VALID_REASONS = {code for code, _ in EmployeeSalaryConfig.REASON_CHOICES}
_EDITABLE_CYCLE_STATUSES = (
    PayrollCycle.STATUS_DRAFT,
    PayrollCycle.STATUS_ATTENDANCE_PENDING,
    PayrollCycle.STATUS_ATTENDANCE_APPROVED,
    PayrollCycle.STATUS_PAYSLIPS_GENERATED,
)


def build_salary_import_template() -> bytes:
    headers = [
        'Employee Code *', 'Monthly CTC *', 'Effective From (YYYY-MM-DD) *',
        'Salary Structure', 'PF Mode', 'ESI Mode', 'Reason', 'Note',
    ]
    sample = [['EMP001', 50000, date.today().isoformat(), '', 'branch', 'state', 'initial', 'Bulk import']]
    instructions = [
        ('Employee Code *', 'Exact active employee code in the system (e.g. SB001).'),
        ('Monthly CTC *', 'Monthly CTC in rupees, greater than 0 (e.g. 50000). Stored as monthly x 12. A file with an Annual CTC column instead is still read.'),
        ('Effective From *', 'Date in YYYY-MM-DD format (e.g. 2026-04-01).'),
        ('Salary Structure', 'Optional active structure name. Blank auto-assigns branch/company default.'),
        ('PF Mode', 'Optional: branch (default), capped, employee_actual, both_actual, or not_applicable.'),
        ('ESI Mode', 'Optional: state (default) or not_applicable.'),
        ('Reason', 'Optional: initial, increment, promotion, market_correction, correction, or other.'),
        ('Note', 'Optional short remark saved on the salary revision record.'),
    ]
    return _styled_workbook('Salary Import', headers, sample, instructions)


def parse_salary_import_rows(uploaded_file, *, user) -> dict:
    raw_rows = read_tabular_rows(uploaded_file)
    is_admin = _is_admin(user)
    active_users = {
        (u.employee_id or '').strip().upper(): u
        for u in User.objects.filter(is_active=True).exclude(employee_id='')
    }
    structures_by_name = {
        s.name.strip().lower(): s for s in SalaryStructure.objects.filter(is_active=True)
    }

    parsed, preview, errors = [], [], []
    seen_codes: set[str] = set()
    for row_num, row in raw_rows:
        code = str(row.get('employee code') or '').strip()
        try:
            if not code:
                raise ValueError('Employee Code is required.')
            emp = active_users.get(code.upper())
            if emp is None:
                raise ValueError(f'No active employee found with code "{code}".')
            if not is_admin and emp.branch != user.branch:
                raise ValueError(f'Employee "{code}" belongs to another branch.')
            if code.upper() in seen_codes:
                raise ValueError(f'Duplicate Employee Code "{code}" in the same file.')
            seen_codes.add(code.upper())

            # Salary is entered as a MONTHLY CTC; files made from the older template carry an Annual CTC column instead.
            if str(row.get('monthly ctc') or '').strip():
                monthly = _parse_decimal(row.get('monthly ctc'), 'Monthly CTC', required=True, allow_zero=False)
                annual_ctc = (monthly * 12).quantize(_TWO_DP)
            else:
                annual_ctc = _parse_decimal(row.get('annual ctc'), 'Monthly CTC', required=True, allow_zero=False)
            eff_date = _parse_date(row.get('effective from'), 'Effective From')
            struct_name = str(row.get('salary structure') or '').strip()
            structure = None
            if struct_name:
                structure = structures_by_name.get(struct_name.lower())
                if structure is None:
                    raise ValueError(f'Active salary structure "{struct_name}" not found.')
            else:
                default_id = _resolve_structure_for_employee(emp)
                if default_id:
                    structure = SalaryStructure.objects.filter(pk=default_id).first()

            pf_mode = str(row.get('pf mode') or EmployeeSalaryConfig.PF_MODE_BRANCH).strip().lower()
            if pf_mode not in EmployeeSalaryConfig.PF_MODES:
                raise ValueError(f'Invalid PF Mode "{pf_mode}".')
            esi_mode = str(row.get('esi mode') or EmployeeSalaryConfig.ESI_MODE_STATE).strip().lower()
            if esi_mode not in EmployeeSalaryConfig.ESI_MODES:
                raise ValueError(f'Invalid ESI Mode "{esi_mode}".')
            reason = str(row.get('reason') or EmployeeSalaryConfig.REASON_INITIAL).strip().lower()
            if reason and reason not in _VALID_REASONS:
                raise ValueError(f'Invalid Reason "{reason}".')
            note = str(row.get('note') or '').strip()[:200]

            parsed.append({
                'employee': emp, 'annual_ctc': annual_ctc, 'effective_from': eff_date,
                'salary_structure': structure, 'pf_mode': pf_mode, 'esi_mode': esi_mode,
                'reason': reason, 'reason_note': note,
            })
            preview.append({
                'row': row_num, 'employee_code': emp.employee_id, 'employee_name': emp.full_name,
                'annual_ctc': str(annual_ctc), 'monthly_ctc': str((annual_ctc / 12).quantize(_TWO_DP)),
                'effective_from': eff_date.isoformat(),
                'structure': structure.name if structure else 'Default', 'pf_mode': pf_mode, 'esi_mode': esi_mode,
            })
        except ValueError as exc:
            errors.append({'row': row_num, 'employee_code': code, 'error': str(exc)})

    return {
        'total_rows': len(raw_rows),
        'valid_count': len(parsed),
        'error_count': len(errors),
        'preview': preview[:30],
        'errors': errors,
        'parsed': parsed,
    }


def _audit_rows(user, action: str, rows: list[dict]) -> None:
    """One audit row per employee whose pay the import changed, with the old and new figures, so nothing is lost."""
    from apps.accounts.models import AuditLog
    AuditLog.objects.bulk_create([
        AuditLog(user=user, action=action, module='payroll', object_id=str(row['employee_id']), changes=row['changes'],
                 branch=row['branch'])
        for row in rows
    ])


def _same_salary(current, row: dict) -> bool:
    return bool(current and current.annual_ctc == row['annual_ctc'] and current.effective_from == row['effective_from']
                and current.salary_structure_id == getattr(row['salary_structure'], 'pk', None)
                and current.pf_mode == row['pf_mode'] and current.esi_mode == row['esi_mode'])


@transaction.atomic
def commit_salary_import(parsed_rows: list[dict], *, user=None) -> int:
    current = {config.employee_id: config for config in
               EmployeeSalaryConfig.objects.filter(employee_id__in=[r['employee'].id for r in parsed_rows], is_active=True)}
    # A row identical to the person's current salary changes nothing: skip it (no new version, no audit noise).
    parsed_rows = [r for r in parsed_rows if not _same_salary(current.get(r['employee'].id), r)]
    emp_ids = [r['employee'].id for r in parsed_rows]
    EmployeeSalaryConfig.objects.filter(employee_id__in=emp_ids, is_active=True).update(is_active=False)
    _audit_rows(user, 'salary_imported', [{
        'employee_id': r['employee'].id, 'branch': r['employee'].branch or '',
        'changes': {'old_annual_ctc': str(current[r['employee'].id].annual_ctc) if r['employee'].id in current else None,
                    'new_annual_ctc': str(r['annual_ctc']), 'effective_from': r['effective_from'].isoformat(),
                    'reason': r['reason']},
    } for r in parsed_rows])
    objs = [
        EmployeeSalaryConfig(
            employee=r['employee'],
            annual_ctc=r['annual_ctc'],
            effective_from=r['effective_from'],
            salary_structure=r['salary_structure'],
            pf_mode=r['pf_mode'],
            esi_mode=r['esi_mode'],
            reason=r['reason'],
            reason_note=r['reason_note'],
            is_active=True,
        )
        for r in parsed_rows
    ]
    EmployeeSalaryConfig.objects.bulk_create(objs)
    return len(objs)


def build_payslip_import_template(cycle: PayrollCycle) -> bytes:
    headers = [
        'Employee Code *', 'Basic *', 'HRA', 'Special Allowance',
        'Reimbursements', 'Bonus', 'Total Working Days', 'LOP Days', 'LOP Deduction',
        'PF Employee', 'PF Employer', 'ESI Employee', 'ESI Employer',
        'PT Deduction', 'LWF Employee', 'LWF Employer', 'Income Tax (TDS)',
    ]
    qs = User.objects.filter(is_active=True).exclude(employee_id='').order_by('employee_id')
    if cycle.branch_id:
        qs = qs.filter(branch=cycle.branch.branch_name)
    employees = list(qs[:50])
    sample_rows = [
        [emp.employee_id, 0, 0, 0, 0, 0, 26, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
        for emp in employees
    ] or [['EMP001', 16200, 8100, 2700, 0, 0, 26, 0, 0, 1944, 3000, 0, 0, 200, 0, 0, 0]]
    instructions = [
        ('Employee Code *', 'Exact employee code matching an employee in this cycle.'),
        ('Basic *', 'Monthly basic salary earned (rupees).'),
        ('HRA / Special Allowance / Reimbursements / Bonus', 'Other earning components in rupees (0 if none).'),
        ('Total Working Days / LOP Days / LOP Deduction', 'Working days (default 26), LOP days, and LOP deduction amount.'),
        ('PF / ESI / PT / LWF / Income Tax', 'Employee & employer statutory amounts. Gross, Total Deductions, and Net Pay are calculated automatically.'),
    ]
    return _styled_workbook('Payroll Import', headers, sample_rows, instructions)


def parse_payslip_import_rows(uploaded_file, cycle: PayrollCycle, *, user) -> dict:
    if cycle.status not in _EDITABLE_CYCLE_STATUSES:
        raise ValueError('Cannot import payslips into a finalized, paid, or cancelled payroll cycle.')

    raw_rows = read_tabular_rows(uploaded_file)
    is_admin = _is_admin(user)
    users_by_code = {
        (u.employee_id or '').strip().upper(): u
        for u in User.objects.exclude(employee_id='')
    }
    existing_by_emp = {
        p.employee_id: p for p in EmployeePayslip.objects.filter(cycle=cycle)
    }
    active_ctc_by_emp = {
        cfg.employee_id: cfg
        for cfg in EmployeeSalaryConfig.objects.filter(is_active=True).select_related('salary_structure')
    }

    parsed, preview, errors = [], [], []
    seen_codes: set[str] = set()
    for row_num, row in raw_rows:
        code = str(row.get('employee code') or '').strip()
        try:
            if not code:
                raise ValueError('Employee Code is required.')
            emp = users_by_code.get(code.upper())
            if emp is None:
                raise ValueError(f'No employee found with code "{code}".')
            if cycle.branch_id and emp.branch != cycle.branch.branch_name:
                raise ValueError(f'Employee "{code}" does not belong to branch "{cycle.branch.branch_name}".')
            if not is_admin and emp.branch != user.branch:
                raise ValueError(f'Employee "{code}" belongs to another branch.')
            if code.upper() in seen_codes:
                raise ValueError(f'Duplicate Employee Code "{code}" in the same file.')
            seen_codes.add(code.upper())

            basic = _parse_decimal(row.get('basic'), 'Basic', required=True)
            hra = _parse_decimal(row.get('hra'), 'HRA')
            special = _parse_decimal(row.get('special allowance'), 'Special Allowance')
            reimb = _parse_decimal(row.get('reimbursements'), 'Reimbursements')
            bonus = _parse_decimal(row.get('bonus'), 'Bonus')
            working_days = int(_parse_decimal(row.get('total working days') or 26, 'Total Working Days', allow_zero=False))
            lop_days = _parse_decimal(row.get('lop days'), 'LOP Days')
            if lop_days > working_days:
                raise ValueError('LOP Days cannot exceed Total Working Days.')
            lop_ded = _parse_decimal(row.get('lop deduction'), 'LOP Deduction')
            pf_emp = _parse_decimal(row.get('pf employee'), 'PF Employee')
            pf_er = _parse_decimal(row.get('pf employer'), 'PF Employer')
            esi_emp = _parse_decimal(row.get('esi employee'), 'ESI Employee')
            esi_er = _parse_decimal(row.get('esi employer'), 'ESI Employer')
            pt = _parse_decimal(row.get('pt deduction'), 'PT Deduction')
            lwf_emp = _parse_decimal(row.get('lwf employee'), 'LWF Employee')
            lwf_er = _parse_decimal(row.get('lwf employer'), 'LWF Employer')
            tds = _parse_decimal(row.get('income tax') or row.get('tds'), 'Income Tax (TDS)')

            gross = (basic + hra + special + reimb + bonus).quantize(_TWO_DP, rounding=ROUND_HALF_UP)
            total_ded = (lop_ded + pf_emp + esi_emp + pt + lwf_emp + tds).quantize(_TWO_DP, rounding=ROUND_HALF_UP)
            net_pay = (gross - total_ded).quantize(_TWO_DP, rounding=ROUND_HALF_UP)
            sal_cfg = active_ctc_by_emp.get(emp.id)
            monthly_ctc = (sal_cfg.annual_ctc / Decimal('12')).quantize(_TWO_DP, rounding=ROUND_HALF_UP) if sal_cfg else gross
            annual_ctc = sal_cfg.annual_ctc if sal_cfg else (gross * Decimal('12')).quantize(_TWO_DP, rounding=ROUND_HALF_UP)
            pf_wage_base = basic if (pf_emp > 0 or pf_er > 0) else _ZERO
            action = 'update' if emp.id in existing_by_emp else 'create'

            parsed.append({
                'employee': emp,
                'existing': existing_by_emp.get(emp.id),
                'fields': {
                    'salary_structure': sal_cfg.salary_structure if sal_cfg else None,
                    'annual_ctc': annual_ctc, 'monthly_ctc': monthly_ctc,
                    'basic': basic, 'hra': hra, 'special_allowance': special,
                    'reimbursements': reimb, 'bonus': bonus, 'gross_earnings': gross,
                    'total_working_days': working_days, 'lop_days': lop_days, 'lop_deduction': lop_ded,
                    'pf_wage_base': pf_wage_base, 'pf_employee': pf_emp, 'pf_employer': pf_er,
                    'esi_employee': esi_emp, 'esi_employer': esi_er,
                    'pt_deduction': pt, 'lwf_employee': lwf_emp, 'lwf_employer': lwf_er,
                    'income_tax': tds, 'total_deductions': total_ded, 'net_pay': net_pay,
                },
            })
            preview.append({
                'row': row_num, 'employee_code': emp.employee_id, 'employee_name': emp.full_name,
                'gross_earnings': str(gross), 'total_deductions': str(total_ded), 'net_pay': str(net_pay),
                'action': action,
            })
        except ValueError as exc:
            errors.append({'row': row_num, 'employee_code': code, 'error': str(exc)})

    return {
        'total_rows': len(raw_rows),
        'valid_count': len(parsed),
        'error_count': len(errors),
        'preview': preview[:30],
        'errors': errors,
        'parsed': parsed,
    }


@transaction.atomic
def commit_payslip_import(parsed_rows: list[dict], cycle: PayrollCycle, *, user=None) -> dict:
    created, updated = 0, 0
    audit = []
    for item in parsed_rows:
        existing = item['existing']
        new = item['fields']
        old = {key: str(getattr(existing, key)) for key in ('gross_earnings', 'total_deductions', 'net_pay')
               if existing is not None and hasattr(existing, key)}
        audit.append({'employee_id': item['employee'].id, 'branch': item['employee'].branch or '',
                      'changes': {'cycle': str(cycle.pk), 'replaced_existing': existing is not None, 'old': old,
                                  'new': {key: str(new[key]) for key in ('gross_earnings', 'total_deductions', 'net_pay')
                                          if key in new}}})
        if existing is not None:
            for field, val in item['fields'].items():
                setattr(existing, field, val)
            existing.save()
            updated += 1
        else:
            EmployeePayslip.objects.create(cycle=cycle, employee=item['employee'], **item['fields'])
            created += 1

    if cycle.status in (PayrollCycle.STATUS_DRAFT, PayrollCycle.STATUS_ATTENDANCE_PENDING, PayrollCycle.STATUS_ATTENDANCE_APPROVED):
        cycle.status = PayrollCycle.STATUS_PAYSLIPS_GENERATED
        cycle.save(update_fields=['status', 'updated_at'])

    _audit_rows(user, 'payslip_imported', audit)
    return {'created': created, 'updated': updated, 'total': created + updated}

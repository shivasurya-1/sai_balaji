"""Sai Balaji reports: attendance for a pay period, leave balances, LOP, PF/ESI, payroll register and loan balances.

Every report is limited to the employees in the signed-in person's data scope (core.access.employees_in_scope), so it
never shows more than their own screens do. Money columns are numbers (Decimal) so Excel can add them up; the payroll
reports end with a totals row."""
from __future__ import annotations

import datetime
from decimal import Decimal

MAX_ROWS = 20000


def _scoped_users(user):
    from apps.accounts.models import User
    from core.access import employees_in_scope
    return User.objects.filter(employees_in_scope(user)).exclude(employee_id='').distinct()


def _person(user) -> str:
    return (user.full_name or user.email) if user else ''


def _totals(label_columns: int, rows: list[list]) -> list:
    """A 'Total' row summing every numeric column after the first label_columns columns."""
    if not rows:
        return []
    total = ['Total'] + [''] * (label_columns - 1)
    for index in range(label_columns, len(rows[0])):
        values = [row[index] for row in rows if isinstance(row[index], (int, float, Decimal))]
        total.append(sum(values, Decimal('0')) if values else '')
    return total


# ── Pay cycles (the filter for the payroll reports) ───────────────────────────

def cycle_options() -> tuple[tuple[str, str], ...]:
    from apps.payroll.models import PayrollCycle
    cycles = PayrollCycle.objects.exclude(status=PayrollCycle.STATUS_CANCELLED).order_by('-cycle_start')[:24]
    return (('', 'Latest pay cycle'),) + tuple(
        (str(cycle.pk), f'{cycle.cycle_start:%d %b %Y} – {cycle.cycle_end:%d %b %Y} ({cycle.get_status_display()})')
        for cycle in cycles)


def _cycle(params: dict):
    from apps.payroll.models import PayrollCycle
    cycles = PayrollCycle.objects.exclude(status=PayrollCycle.STATUS_CANCELLED)
    if params.get('cycle'):
        return cycles.filter(pk=params['cycle']).first()
    return cycles.order_by('-cycle_start').first()


def _payslips(user, params: dict):
    from apps.payroll.models import EmployeePayslip
    cycle = _cycle(params)
    if cycle is None:
        return []
    return list(EmployeePayslip.objects.filter(cycle=cycle, employee__in=_scoped_users(user))
                .select_related('employee').order_by('employee__employee_id')[:MAX_ROWS])


def _sum_json(values) -> Decimal:
    total = Decimal('0')
    for value in (values or {}).values():
        try:
            total += Decimal(str(value))
        except Exception:   # a non-numeric entry in the breakdown is not money
            continue
    return total


# ── Builders ──────────────────────────────────────────────────────────────────

def payroll_register(user, params: dict):
    from apps.dashboard.services_reports import ReportData
    headers = ['Employee ID', 'Name', 'Branch', 'Designation', 'Working days', 'LOP days', 'Basic', 'HRA', 'Special allowance',
               'Other earnings', 'Reimbursements', 'Bonus', 'Gross', 'PF', 'ESI', 'Professional tax', 'Income tax',
               'Other deductions', 'Total deductions', 'Net pay', 'Payslip status']
    rows = [[
        slip.employee.employee_id, _person(slip.employee), slip.employee.branch, slip.employee.designation,
        slip.total_working_days, slip.lop_days, slip.basic, slip.hra, slip.special_allowance, _sum_json(slip.other_earnings),
        slip.reimbursements, slip.bonus, slip.gross_earnings, slip.pf_employee, slip.esi_employee, slip.pt_deduction,
        slip.income_tax, _sum_json(slip.other_deductions), slip.total_deductions, slip.net_pay, slip.get_status_display(),
    ] for slip in _payslips(user, params)]
    totals = _totals(4, [row[:-1] for row in rows])
    return ReportData(headers, rows + ([totals + ['']] if totals else []))


def pf_esi(user, params: dict):
    from apps.dashboard.services_reports import ReportData
    headers = ['Employee ID', 'Name', 'Branch', 'Gross', 'PF wages', 'PF employee', 'PF employer', 'ESI employee', 'ESI employer']
    rows = [[
        slip.employee.employee_id, _person(slip.employee), slip.employee.branch, slip.gross_earnings,
        slip.pf_wage_base if slip.pf_wage_base is not None else Decimal('0'), slip.pf_employee, slip.pf_employer,
        slip.esi_employee, slip.esi_employer,
    ] for slip in _payslips(user, params)]
    totals = _totals(3, rows)
    return ReportData(headers, rows + ([totals] if totals else []))


def lop(user, params: dict):
    from apps.dashboard.services_reports import ReportData
    headers = ['Employee ID', 'Name', 'Branch', 'Designation', 'Working days', 'LOP days', 'LOP deduction']
    rows = [[
        slip.employee.employee_id, _person(slip.employee), slip.employee.branch, slip.employee.designation,
        slip.total_working_days, slip.lop_days, slip.lop_deduction,
    ] for slip in _payslips(user, params) if slip.lop_days]
    totals = _totals(4, rows)
    return ReportData(headers, rows + ([totals] if totals else []))


def loan_balances(user, params: dict):
    from apps.dashboard.services_reports import ReportData
    from apps.payroll.models import EmployeeLoan
    # Every branch, like the Loans & Advances screen: can_access_report lets only Admin run this report.
    loans = EmployeeLoan.objects.select_related('employee', 'loan_type')
    if params.get('status'):
        loans = loans.filter(status=params['status'])
    headers = ['Employee ID', 'Name', 'Branch', 'Type', 'Given on', 'Amount', 'Monthly instalment', 'Repaid', 'Outstanding', 'Status']
    rows = [[
        loan.employee.employee_id, _person(loan.employee), loan.employee.branch, loan.loan_type.name, str(loan.disbursement_date),
        loan.principal_amount, loan.monthly_installment or Decimal('0'), loan.principal_amount - loan.outstanding_balance,
        loan.outstanding_balance, loan.get_status_display(),
    ] for loan in loans.order_by('employee__employee_id', 'disbursement_date')[:MAX_ROWS]]
    totals = _totals(5, [row[:-1] for row in rows])
    return ReportData(headers, rows + ([totals + ['']] if totals else []))


def _period(params: dict) -> tuple[datetime.date, datetime.date]:
    from apps.hrms.services_leave_rules import last_completed_pay_period
    start, end = last_completed_pay_period(datetime.date.today())
    start = params.get('from') or start
    end = params.get('to') or end
    return (start, end) if start <= end else (end, start)


def attendance_period(user, params: dict):
    """One row per employee for a date range (default: the last completed pay period). LOP days count absent and
    incomplete days, the same rule as the payroll attendance approval."""
    from django.db.models import Count, Q, Sum

    from apps.attendance.models import AttendanceRecord
    from apps.dashboard.services_reports import ReportData

    start, end = _period(params)
    summary = (AttendanceRecord.objects.filter(date__range=[start, end], employee__in=_scoped_users(user))
               .values('employee__employee_id', 'employee__full_name', 'employee__branch')
               .annotate(present=Count('id', filter=Q(status='present')), late=Count('id', filter=Q(status='late')),
                         half=Count('id', filter=Q(status='half_day')), absent=Count('id', filter=Q(status='absent')),
                         incomplete=Count('id', filter=Q(status='incomplete')), leave=Count('id', filter=Q(status='on_leave')),
                         weekly_off=Count('id', filter=Q(status='weekly_off')), holiday=Count('id', filter=Q(status='holiday')),
                         minutes=Sum('total_working_minutes'))
               .order_by('employee__employee_id')[:MAX_ROWS])
    headers = ['Employee ID', 'Name', 'Branch', 'From', 'To', 'Present', 'Late', 'Half days', 'Absent', 'Incomplete', 'On leave',
               'Weekly off', 'Holiday', 'LOP days', 'Hours worked']
    rows = [[
        row['employee__employee_id'], row['employee__full_name'], row['employee__branch'], str(start), str(end), row['present'],
        row['late'], row['half'], row['absent'], row['incomplete'], row['leave'], row['weekly_off'], row['holiday'],
        row['absent'] + row['incomplete'], round(Decimal(row['minutes'] or 0) / 60, 1),
    ] for row in summary]
    return ReportData(headers, rows)


def leave_year_options() -> tuple[tuple[str, str], ...]:
    from apps.hrms.services_leave_rules import leave_year_bounds, leave_year_for
    current = leave_year_for(datetime.date.today())
    options = [('', 'Current leave year')]
    for year in range(current, current - 4, -1):
        start, end = leave_year_bounds(year)
        options.append((str(year), f'{start:%b %Y} – {end:%b %Y}'))
    return tuple(options)


def leave_balances(user, params: dict):
    from apps.dashboard.services_reports import ReportData
    from apps.hrms.models import LeaveBalance
    from apps.hrms.services_leave_rules import leave_year_for

    year = int(params['year']) if params.get('year') else leave_year_for(datetime.date.today())
    balances = (LeaveBalance.objects.filter(year=year, employee__in=_scoped_users(user))
                .select_related('employee', 'leave_type_ref').order_by('employee__employee_id', 'leave_type')[:MAX_ROWS])
    headers = ['Employee ID', 'Name', 'Branch', 'Leave type', 'Leave year', 'Entitled (incl. carried)', 'Carried forward', 'Used', 'Available']
    rows = [[
        balance.employee.employee_id, _person(balance.employee), balance.employee.branch, balance.get_leave_type_display(), year,
        balance.total_days, balance.carried_forward, balance.used_days, balance.available_days,
    ] for balance in balances]
    return ReportData(headers, rows)

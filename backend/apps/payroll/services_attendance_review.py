"""Payroll figures for the existing attendance approval screen (views/attendance_approval.py: attendance-summary and
attendance-daily), so managers, HR and the payroll run's Approval step see the numbers the payslip will use.

In "HR only" mode (PayrollSettings.approval_levels == HR) Admin or HR reviews the run's attendance there, corrects days through
the HR attendance editor (apps.attendance records/ endpoints) and submits it through approve-attendance
(services_attendance_review_actions.submit_attendance).
"""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from apps.attendance.models import AttendanceRecord
from apps.payroll.engine.attendance_summary import attendance_summary
from apps.payroll.engine.legacy import _eligible_employees_qs
from apps.payroll.models import PayrollCycle, PayrollSettings
from core.permissions import has_perm


def is_hr_only() -> bool:
    settings_obj = PayrollSettings.objects.first()
    return bool(settings_obj and settings_obj.approval_levels == PayrollSettings.APPROVAL_HR)


def can_review(user) -> bool:
    """Head Office HR (the payroll edit right) or Admin (settings.edit); a superuser passes has_perm."""
    return has_perm(user, 'payroll.edit') or has_perm(user, 'settings.edit')


def cycle_in_scope(user, cycle: PayrollCycle) -> bool:
    """Whole-company seats and Admin (settings.edit, as the pending-approval list) see every cycle; anyone else only their own branch's cycle (never a company-wide one)."""
    from apps.payroll.views.shared import _is_admin, _resolve_user_branch

    if _is_admin(user) or has_perm(user, 'settings.edit'):
        return True
    branch = _resolve_user_branch(user)
    return bool(cycle.branch_id and branch is not None and branch.pk == cycle.branch_id)


def day_basis() -> tuple[bool, int]:
    settings_obj = PayrollSettings.objects.first()
    use_calendar = bool(settings_obj and settings_obj.pay_day_basis == PayrollSettings.DAY_BASIS_CALENDAR)
    return use_calendar, (settings_obj.default_working_days_per_month if settings_obj else 26)


def _num(value) -> float:
    return float(Decimal(value))


def payroll_fields(figures, use_calendar: bool, default_days: int) -> dict:
    """The engine's figures for one employee, as extra keys on an attendance-summary row."""
    days = figures.pay_days(use_calendar, default_days)
    lop = figures.total_lop
    return {
        'in_payroll': True, 'pay_days': days, 'late_lop': _num(figures.late_lop), 'leave_lop': _num(figures.leave_lop),
        'lop_days': _num(lop), 'paid_days': _num(max(Decimal('0'), Decimal(days) - lop)),
    }


def _empty_row(employee) -> dict:
    return {
        'employee_id': employee.employee_id, 'employee_uuid': str(employee.id), 'full_name': employee.full_name,
        'department': employee.department or '—', 'designation': employee.designation or '—',
        'present_days': 0, 'late_days': 0, 'half_days': 0, 'absent_days': 0, 'incomplete_days': 0, 'on_leave_days': 0,
        'lop_days': 0, 'working_hours': 0,
    }


def with_payroll_figures(cycle: PayrollCycle, rows: list, include_everyone_paid: bool) -> list:
    """Add the engine's LOP / paid-day figures to the summary rows. With include_everyone_paid (HR / Admin), the rows become
    exactly the run's payroll population: people with no attendance record are added, people the run does not pay are dropped."""
    eligible = list(_eligible_employees_qs(cycle).order_by('full_name', 'employee_id'))
    figures = attendance_summary(eligible, cycle)
    use_calendar, default_days = day_basis()
    by_uuid = {row['employee_uuid']: row for row in rows}
    if include_everyone_paid:
        rows = []
        for employee in eligible:
            by_uuid.setdefault(str(employee.id), _empty_row(employee))
            rows.append(by_uuid[str(employee.id)])
    for employee in eligible:
        row = by_uuid.get(str(employee.id))
        if row is not None:
            row.update(payroll_fields(figures[employee.id], use_calendar, default_days))
    return rows


def review_state(cycle: PayrollCycle, user) -> dict:
    """What the Approval step needs about the run: who submitted and whether days can still be changed from it."""
    submitter = cycle.attendance_approved_by_l2 or cycle.attendance_approved_by_l1
    submitted_at = cycle.attendance_l2_approved_at or cycle.attendance_l1_approved_at
    hr_only = is_hr_only()
    return {
        'approval_levels': PayrollSettings.APPROVAL_HR if hr_only else None,
        'is_submitted': cycle.status not in (PayrollCycle.STATUS_DRAFT, PayrollCycle.STATUS_ATTENDANCE_PENDING),
        'can_edit_days': hr_only and cycle.status == PayrollCycle.STATUS_ATTENDANCE_PENDING and can_review(user),
        'submitted_by': submitter.full_name if submitter else None,
        'submitted_at': submitted_at.isoformat() if submitted_at else None,
    }


def _approved_leave_by_day(employee, start, end) -> dict:
    from apps.hrms.models import REQ_APPROVED, LeaveRequest

    by_day = {}
    for leave in LeaveRequest.objects.filter(
        employee=employee, status=REQ_APPROVED, start_date__lte=end, end_date__gte=start,
    ).select_related('leave_type_ref'):
        label = leave.leave_type_ref.name if leave.leave_type_ref_id else leave.leave_type
        current = max(leave.start_date, start)
        while current <= min(leave.end_date, end):
            by_day[current.isoformat()] = {'type': label, 'is_unpaid': bool(leave.is_lwp or leave.lop_days > 0)}
            current += timedelta(days=1)
    return by_day


def _hr_changed_record_ids(record_ids) -> set:
    from apps.attendance.models import AttendanceAuditLog

    return set(AttendanceAuditLog.objects.filter(
        record_id__in=record_ids, event=AttendanceAuditLog.EVENT_MANUALLY_EDITED,
    ).values_list('record_id', flat=True))


def _time(value) -> str:
    return value.strftime('%H:%M') if value else ''


def with_day_details(cycle: PayrollCycle, employee, days: list) -> list:
    """Add to each attendance-daily day what the HR day editor needs (record id, times, note), any approved leave, whether HR
    changed it, and whether the day is inside the employee's employed window (only those count for pay)."""
    records = {r.date.isoformat(): r for r in AttendanceRecord.objects.filter(
        employee=employee, date__range=(cycle.cycle_start, cycle.cycle_end))}
    changed = _hr_changed_record_ids([r.id for r in records.values()])
    leave_by_day = _approved_leave_by_day(employee, cycle.cycle_start, cycle.cycle_end)
    window = attendance_summary([employee], cycle)[employee.id].window
    for day in days:
        record = records.get(day['date'])
        day.update({
            'record_id': str(record.id) if record else None,
            'clock_in': _time(record.first_punch_in) if record else '',
            'clock_out': _time(record.last_punch_out) if record else '',
            'note': (record.note or '') if record else '',
            'leave': leave_by_day.get(day['date']),
            'hr_changed': bool(record and record.id in changed),
            'in_window': window[0].isoformat() <= day['date'] <= window[1].isoformat(),
        })
    return days

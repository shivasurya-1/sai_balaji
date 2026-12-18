"""HR creating or editing one attendance day — the single write path behind the HR attendance editor
(views HRAttendanceCreateView / HRAttendanceDetailView.patch) and the payroll run's Approval step.

Both callers check the permission and the person's scope first; this module applies the business rules (payroll lock,
employment window, today's clock-in, hours, punch sync) and writes the AttendanceAuditLog entry the record's audit trail shows.
"""
from __future__ import annotations

import datetime

from apps.attendance.models import AttendanceAuditLog, AttendanceRecord
from apps.attendance.services_audit_log import write_audit_log


class HRRecordWriteError(Exception):
    """The write was refused; `message` is shown to the user, `http_status` is the response code."""

    def __init__(self, message: str, http_status: int = 400):
        super().__init__(message)
        self.message = message
        self.http_status = http_status


def describe(record: AttendanceRecord | None) -> str:
    """The audit trail's one-line picture of a day."""
    if record is None:
        return 'No Record'
    return f"{record.status} | {record.first_punch_in or '—'} → {record.last_punch_out or '—'}"


_SUBMITTED_RUN_STATUSES = ('attendance_approved', 'processing', 'payslips_generated', 'query_window_open')


def _refuse_if_payroll_locked(employee, target_date: datetime.date) -> None:
    """Paid / closed runs lock their dates. In "HR only" payroll mode a run whose attendance Admin / HR has submitted also locks
    its dates for the people it pays (its branch, or everyone for a company-wide run)."""
    from django.db.models import Q

    from apps.payroll.models import PayrollCycle, PayrollSettings

    covering = PayrollCycle.objects.filter(cycle_start__lte=target_date, cycle_end__gte=target_date)
    locked = covering.filter(status__in=['paid', 'closed']).first()
    if locked:
        raise HRRecordWriteError(f'This date is locked — payroll cycle is {locked.get_status_display()}.', 409)
    if not PayrollSettings.objects.filter(approval_levels=PayrollSettings.APPROVAL_HR).exists():
        return
    submitted = covering.filter(status__in=_SUBMITTED_RUN_STATUSES).filter(
        Q(branch__isnull=True) | Q(branch__branch_name=getattr(employee, 'branch', '') or '')).first()
    if submitted:
        raise HRRecordWriteError(
            'Attendance for this date was submitted in its payroll run and is locked. '
            f'(Run {submitted.cycle_start:%d %b %Y} – {submitted.cycle_end:%d %b %Y}, {submitted.get_status_display()}.)', 409)


def _minutes_between(clock_in, clock_out) -> int:
    if not (clock_in and clock_out):
        return 0
    dummy = datetime.date(2000, 1, 1)
    t_in = datetime.datetime.combine(dummy, clock_in)
    t_out = datetime.datetime.combine(dummy, clock_out)
    if t_out < t_in:
        t_out = datetime.datetime.combine(dummy + datetime.timedelta(days=1), clock_out)
    return max(0, int((t_out - t_in).total_seconds() / 60))


def create_hr_record(actor, employee, data: dict) -> AttendanceRecord:
    """A day with no record: create it. `data` is HRAttendanceManualCreateSerializer.validated_data (without employee_id)."""
    from apps.accounts.services_lifecycle_status import attendance_date_problem
    from apps.attendance.services_manual_punches import sync_manual_punches, todays_clock_in_problem

    target_date = data['date']
    # No attendance for a day before the employee joined, with no joining date on record, or after their last working day.
    # There is no override: HR corrects the joining date first (which is audited), then records the day.
    not_employed = attendance_date_problem(employee, target_date)
    if not_employed:
        raise HRRecordWriteError(not_employed, 400)
    _refuse_if_payroll_locked(employee, target_date)
    if AttendanceRecord.objects.filter(employee=employee, date=target_date).exists():
        raise HRRecordWriteError('An attendance record already exists for this date. Use edit instead.', 409)

    clock_in, clock_out = data.get('clock_in'), data.get('clock_out')
    missing_time = todays_clock_in_problem(employee, target_date, data['status'], clock_in)
    if missing_time:
        raise HRRecordWriteError(missing_time, 400)

    record = AttendanceRecord.objects.create(
        employee=employee, date=target_date, status=data['status'],
        first_punch_in=clock_in, last_punch_out=clock_out,
        total_working_minutes=_minutes_between(clock_in, clock_out), note=data.get('note', ''),
    )
    # So the employee's own dashboard shows Punch out (not Punch in again) when HR punched them in today.
    sync_manual_punches(employee, target_date, clock_in, clock_out, record.status)
    write_audit_log(
        employee=employee, date=target_date, event=AttendanceAuditLog.EVENT_MANUALLY_EDITED, performed_by=actor,
        record=record, old_value='No Record', new_value=describe(record),
        action='HR manually created attendance record.', remarks=data.get('reason', ''),
    )
    return record


def edit_hr_record(actor, record: AttendanceRecord, data: dict) -> AttendanceRecord:
    """Edit an existing day. `data` is HRAttendanceEditSerializer.validated_data."""
    from apps.attendance.services_hr_edit import apply_hr_edit
    from apps.attendance.services_manual_punches import sync_manual_punches, todays_clock_in_problem

    _refuse_if_payroll_locked(record.employee, record.date)
    # The time that will be on the record after this edit: the one sent, or the one it already has.
    missing_time = todays_clock_in_problem(
        record.employee, record.date, data.get('status', record.status),
        data['clock_in'] if 'clock_in' in data else record.first_punch_in,
    )
    if missing_time:
        raise HRRecordWriteError(missing_time, 400)

    old_value = describe(record)
    apply_hr_edit(record, data)
    record.save()
    # So the employee's own dashboard follows what HR entered (Punch out after an HR punch in).
    sync_manual_punches(record.employee, record.date, record.first_punch_in, record.last_punch_out, record.status)
    write_audit_log(
        employee=record.employee, date=record.date, event=AttendanceAuditLog.EVENT_MANUALLY_EDITED, performed_by=actor,
        record=record, old_value=old_value, new_value=describe(record),
        action='HR manually edited attendance record.', remarks=data.get('reason', ''),
    )
    return record

"""Attendance -> loss-of-pay figures per employee, counted exactly as the payroll engine counts them.

Factored out of engine/legacy.py's _run_payroll_processing with no change to the rules, so the payroll run's Approval step
(services_attendance_review) shows HR the very numbers the payslip will use:
  * each employee's employed window in the cycle (joining date / approved last working day / leaver's last record);
  * inside that window: ABSENT = 1 LOP day, HALF_DAY = 0.5, LATE marks -> LOP by the late-mark policy;
  * plus approved unpaid leave (LWP / partial LOP) overlapping the cycle;
  * the day divisor: every day of the window on the calendar-days basis, else the days with a working record
    (falling back to PayrollSettings.default_working_days_per_month when there are none).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from apps.attendance.models import AttendanceLateMarkRules, AttendanceRecord, AttendanceSettings

NON_WORKING_STATUSES = {AttendanceRecord.STATUS_WEEKLY_OFF, AttendanceRecord.STATUS_HOLIDAY}
PRESENT_STATUSES = {AttendanceRecord.STATUS_PRESENT, AttendanceRecord.STATUS_LATE}


@dataclass
class EmployeeAttendance:
    """One employee's attendance figures for a cycle, as the engine uses them."""
    window: tuple[date, date]
    proration_factor: Decimal
    working_days: int = 0       # records in the window that are not a weekly off / holiday
    present: int = 0            # present + late days
    absent: int = 0
    half_days: int = 0
    late_marks: int = 0
    on_leave: int = 0
    late_lop: Decimal = Decimal('0')
    leave_lop: Decimal = Decimal('0')

    @property
    def window_days(self) -> int:
        start, end = self.window
        return max(0, (end - start).days + 1)

    @property
    def total_lop(self) -> Decimal:
        # Same expression, same order as the engine always used.
        return Decimal(self.absent) + (Decimal(self.half_days) * Decimal('0.5')) + self.late_lop + self.leave_lop

    def pay_days(self, use_calendar_days: bool, default_working_days: int) -> int:
        """The engine's day divisor (total_working_days on the payslip)."""
        if use_calendar_days:
            return self.window_days
        return self.working_days or default_working_days


def late_lop_rule() -> tuple[int, Decimal]:
    """(late marks per LOP trigger, LOP per trigger) from the active attendance settings; (0, 0) when switched off."""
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
    return late_per_lop, late_lop_unit


def _records_by_employee(employee_ids, cycle) -> dict:
    """employee id -> [(date, status)] for the whole cycle, one query."""
    records_by_emp: dict = defaultdict(list)
    for rec in AttendanceRecord.objects.filter(
        employee_id__in=employee_ids,
        date__range=(cycle.cycle_start, cycle.cycle_end),
    ).only('employee_id', 'status', 'date'):
        records_by_emp[rec.employee_id].append((rec.date, rec.status))
    return records_by_emp


def _count_into(summary: EmployeeAttendance, records) -> None:
    eff_start, eff_end = summary.window
    for rec_date, rec_status in records:
        if not (eff_start <= rec_date <= eff_end):
            continue
        if rec_status not in NON_WORKING_STATUSES:
            summary.working_days += 1
        if rec_status == AttendanceRecord.STATUS_ABSENT:
            summary.absent += 1
        elif rec_status == AttendanceRecord.STATUS_HALF_DAY:
            summary.half_days += 1
        elif rec_status == AttendanceRecord.STATUS_LATE:
            summary.late_marks += 1
        elif rec_status == AttendanceRecord.STATUS_ON_LEAVE:
            summary.on_leave += 1
        if rec_status in PRESENT_STATUSES:
            summary.present += 1


def attendance_summary(employees, cycle) -> dict:
    """employee id -> EmployeeAttendance for every employee in `employees` (a list of User) for `cycle`."""
    from apps.payroll.engine.legacy import (
        _approved_last_working_days,
        _approved_leave_lop_by_employee,
        _proration_windows,
    )

    employee_ids = [e.id for e in employees]
    records_by_emp = _records_by_employee(employee_ids, cycle)
    leave_lop_by_emp = _approved_leave_lop_by_employee(employee_ids, cycle)
    window_by_emp, factor_by_emp = _proration_windows(
        employees, cycle, records_by_emp, _approved_last_working_days(employee_ids),
    )
    late_per_lop, late_lop_unit = late_lop_rule()

    result = {}
    for employee in employees:
        summary = EmployeeAttendance(window=window_by_emp[employee.id], proration_factor=factor_by_emp[employee.id])
        _count_into(summary, records_by_emp.get(employee.id, []))
        # Late marks -> LOP per the configured policy threshold (0 if late-mark LOP is disabled)
        summary.late_lop = (Decimal(summary.late_marks // late_per_lop) * late_lop_unit) if late_per_lop else Decimal('0')
        summary.leave_lop = leave_lop_by_emp.get(employee.id, Decimal('0'))
        result[employee.id] = summary
    return result

"""Leave rules from LeaveRuleSettings: probation, leave year, emergency leave and the monthly extra casual leave.

Every rule reads its numbers from LeaveRuleSettings.current(), so Head Office HR can change them without code."""
from __future__ import annotations

import logging
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import F

from apps.hrms.models_leave_rules import ExtraLeaveCredit, LeaveRuleSettings

logger = logging.getLogger(__name__)

CASUAL = 'casual'
# Attendance statuses that count as a present day for the extra-CL slabs (a half day counts half).
_PRESENT_STATUSES = {'present', 'late', 'on_duty', 'work_from_home'}
_HALF_STATUSES = {'half_day'}


def rules() -> LeaveRuleSettings:
    return LeaveRuleSettings.current()


# ── Probation ─────────────────────────────────────────────────────────────────
def probation_end(employee, settings_row: LeaveRuleSettings | None = None) -> date | None:
    """Last day of the employee's probation, or None when the joining date is unknown. A probation Admin extended in a
    probation review (User.probation_end_override) ends on that date instead."""
    extended_to = getattr(employee, 'probation_end_override', None)
    if extended_to:
        return extended_to
    joined = getattr(employee, 'date_of_joining', None)
    if not joined:
        return None
    days = (settings_row or rules()).probation_days
    return joined + timedelta(days=max(days, 1) - 1) if days else joined - timedelta(days=1)


def on_probation(employee, on_date: date, settings_row: LeaveRuleSettings | None = None) -> bool:
    """True while the employee is within the probation days. No paid leave is given then; absence is loss of pay."""
    end = probation_end(employee, settings_row)
    return end is not None and on_date <= end


# ── Workers' leave ────────────────────────────────────────────────────────────
def is_worker(employee) -> bool:
    """True for a worker: their employment type is numbered as a worker (EmployeeIdScheme), or their ID carries the worker
    letter followed by a digit (W1124001)."""
    import re

    from apps.accounts.models_employee_id import CATEGORY_WORKER, EmployeeIdScheme

    scheme = EmployeeIdScheme.current()
    if scheme.category_for(getattr(employee, 'employee_type', '') or '') == CATEGORY_WORKER:
        return True
    letter = scheme.worker_letter or ''
    return bool(letter) and bool(re.match(rf'{re.escape(letter)}\d', getattr(employee, 'employee_id', '') or ''))


def worker_leave_is_unpaid(employee, settings_row: LeaveRuleSettings | None = None) -> bool:
    """True when every leave day this person takes is loss of pay (LeaveRuleSettings.worker_leave_unpaid and a worker)."""
    return (settings_row or rules()).worker_leave_unpaid and is_worker(employee)


def leave_is_unpaid(employee, leave_type: str) -> bool:
    """True when this leave is loss of pay in full: an unpaid leave type (LeaveType.is_unpaid_lwp), or any leave a worker
    takes while worker leave is set to unpaid. Such a request is stored with is_lwp=True, which payroll counts as LOP."""
    from apps.hrms.services_leave_ledger import is_unpaid_lwp

    return is_unpaid_lwp(leave_type) or worker_leave_is_unpaid(employee)


# ── Leave year ────────────────────────────────────────────────────────────────
def leave_year_for(day: date, settings_row: LeaveRuleSettings | None = None) -> int:
    """The leave year a date falls in, named by the calendar year it starts in (2026 = Apr 2026 - Mar 2027 when the
    leave year starts in April; = Jan-Dec 2026 when it starts in January)."""
    start_month = (settings_row or rules()).leave_year_start_month or 1
    return day.year if day.month >= start_month else day.year - 1


def leave_year_bounds(year: int, settings_row: LeaveRuleSettings | None = None) -> tuple[date, date]:
    start_month = (settings_row or rules()).leave_year_start_month or 1
    start = date(year, start_month, 1)
    end = date(year + 1, start_month, 1) - timedelta(days=1)
    return start, end


# ── Emergency leave ───────────────────────────────────────────────────────────
def emergency_leaves_in_month(employee, day: date, exclude_id=None) -> int:
    """Emergency leaves the employee has asked for (pending or approved) that start in the same month as `day`."""
    from apps.hrms.models import LeaveRequest

    requests = LeaveRequest.objects.filter(
        employee=employee, is_emergency=True, start_date__year=day.year, start_date__month=day.month,
        status__in=('pending', 'l2_pending', 'approved'),
    )
    if exclude_id:
        requests = requests.exclude(pk=exclude_id)
    return requests.count()


def emergency_leave_refusal(employee, start: date, leave_type: str, exclude_id=None) -> str | None:
    """Why an emergency leave cannot be taken, or None. Emergency leave comes out of casual leave and is capped per month."""
    settings_row = rules()
    if settings_row.emergency_leave_max_per_month == 0:
        return 'Emergency leave is turned off.'
    if leave_type != CASUAL:
        return 'Emergency leave is taken from casual leave.'
    if emergency_leaves_in_month(employee, start, exclude_id) >= settings_row.emergency_leave_max_per_month:
        return (f'Only {settings_row.emergency_leave_max_per_month} emergency leaves are allowed in a month. '
                'Any further absence is loss of pay.')
    return None


# ── Monthly extra casual leave ────────────────────────────────────────────────
def extra_cl_days(present_days: Decimal, settings_row: LeaveRuleSettings | None = None) -> Decimal:
    """Extra casual leave earned for `present_days` in one pay period, from the configured slabs."""
    settings_row = settings_row or rules()
    present = min(Decimal(present_days), Decimal(settings_row.extra_cl_base_days))
    for slab in settings_row.extra_cl_slabs or []:
        if Decimal(str(slab.get('min_present', 0))) <= present <= Decimal(str(slab.get('max_present', 0))):
            return Decimal(str(slab.get('days', 0)))
    return Decimal('0')


def present_days_by_employee(employee_ids, start: date, end: date) -> dict:
    from apps.attendance.models import AttendanceRecord

    totals: dict = {}
    for employee_id, status in AttendanceRecord.objects.filter(
        employee_id__in=employee_ids, date__range=(start, end),
    ).values_list('employee_id', 'status'):
        if status in _PRESENT_STATUSES:
            totals[employee_id] = totals.get(employee_id, Decimal('0')) + 1
        elif status in _HALF_STATUSES:
            totals[employee_id] = totals.get(employee_id, Decimal('0')) + Decimal('0.5')
    return totals


def credit_extra_casual_leave(period_start: date, period_end: date) -> dict:
    """Add the extra casual leave each confirmed (post-probation) employee earned in one pay period. Safe to run again:
    an employee/period already handled is skipped."""
    from apps.accounts.models import User
    from apps.hrms.models import LeaveBalance

    settings_row = rules()
    if not settings_row.extra_cl_enabled:
        return {'credited': 0, 'skipped': 'disabled'}
    employees = [
        employee for employee in User.objects.filter(is_active=True, date_of_joining__isnull=False).exclude(employee_id='')
        if not on_probation(employee, period_end, settings_row)
    ]
    done = set(ExtraLeaveCredit.objects.filter(period_start=period_start).values_list('employee_id', flat=True))
    present = present_days_by_employee([employee.pk for employee in employees], period_start, period_end)
    year = leave_year_for(period_end, settings_row)
    credited = 0
    for employee in employees:
        if employee.pk in done:
            continue
        days_present = present.get(employee.pk, Decimal('0'))
        days = extra_cl_days(days_present, settings_row)
        with transaction.atomic():
            ExtraLeaveCredit.objects.create(employee=employee, period_start=period_start, period_end=period_end,
                                            present_days=days_present, days_credited=days)
            if days > 0:
                balance, _ = LeaveBalance.objects.get_or_create(employee=employee, leave_type=CASUAL, year=year)
                LeaveBalance.objects.filter(pk=balance.pk).update(total_days=F('total_days') + days)
                credited += 1
    logger.info('Extra casual leave for %s..%s: %s employee(s) credited', period_start, period_end, credited)
    return {'credited': credited, 'checked': len(employees)}


def last_completed_pay_period(today: date) -> tuple[date, date] | None:
    """The pay period (PayrollSettings cycle days, e.g. 21st to 20th) that ended most recently before `today`."""
    from apps.payroll.models import PayrollSettings

    settings_row = PayrollSettings.objects.first()
    start_day = settings_row.cycle_start_day if settings_row else 21
    end_day = settings_row.cycle_end_day if settings_row else 20
    end = date(today.year, today.month, min(end_day, 28)) if end_day <= 28 else date(today.year, today.month, 28)
    if end >= today:
        previous = today.replace(day=1) - timedelta(days=1)
        end = date(previous.year, previous.month, min(end_day, 28))
    start_month = end.replace(day=1) - timedelta(days=1) if start_day > end_day else end
    start = date(start_month.year, start_month.month, min(start_day, 28))
    return start, end

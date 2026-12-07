"""
Work evidence for a Review Case: what the person actually did in the review period, gathered from data the app already
keeps, so nobody has to look anything up. Read-only. Pay (current CTC), leave by type (sick, maternity...) and earlier
review ratings are for the case's Admin only; anyone else asked for input sees total leave days and no earlier ratings.

Period: the case's period if set; otherwise the last 12 months, never before the joining date.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

PRESENT_STATUSES = {'present', 'late'}
WORKING_STATUSES = PRESENT_STATUSES | {'absent', 'half_day', 'on_leave', 'incomplete'}


def review_period(case) -> tuple[date, date]:
    end = case.period_end or timezone.localdate()
    start = case.period_start or (end - timedelta(days=365))
    joined = case.employee.date_of_joining
    if joined and joined > start:
        start = joined
    return start, end


def _sites(employee, start: date, end: date) -> list[dict]:
    from apps.hrms.models_project import ProjectSiteAssignment
    rows = (ProjectSiteAssignment.objects.filter(employee=employee, effective_from__lte=end)
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=start))
            .select_related('project__project_manager', 'project__branch').order_by('effective_from'))
    return [{'project': row.project.name, 'code': row.project.code, 'from': row.effective_from.isoformat(),
             'to': row.effective_to.isoformat() if row.effective_to else None,
             'in_charge': row.project.project_manager.full_name if row.project.project_manager else '',
             'status': row.project.status} for row in rows]


def _assignments(employee, start: date, end: date) -> list[dict]:
    from apps.hrms.models_project_assignment import ProjectAssignment
    if not employee.employee_id:
        return []
    rows = (ProjectAssignment.objects.filter(employee_code=employee.employee_id)
            .filter(Q(assignment_start_date__isnull=True) | Q(assignment_start_date__lte=end))
            .filter(Q(assignment_end_date__isnull=True) | Q(assignment_end_date__gte=start))
            .order_by('-assignment_start_date')[:20])
    return [{'project': row.project_name, 'role': row.role, 'milestone': row.milestone_name,
             'allocation_percent': float(row.allocation_percent) if row.allocation_percent is not None else None,
             'status': row.assignment_status_display or row.assignment_status} for row in rows]


def _attendance(employee, start: date, end: date) -> dict:
    from apps.attendance.models import AttendanceRecord
    records = AttendanceRecord.objects.filter(employee=employee, date__gte=start, date__lte=end)
    counts = Counter(records.values_list('status', flat=True))
    working = sum(count for status, count in counts.items() if status in WORKING_STATUSES)
    present = sum(counts[status] for status in PRESENT_STATUSES) + counts['half_day'] * Decimal('0.5')
    sundays = records.filter(date__week_day=1, status__in=PRESENT_STATUSES | {'half_day'}).count()
    overtime = records.aggregate(total=Sum('overtime_minutes'))['total'] or 0
    return {
        'working_days': working, 'present_days': float(present), 'absent_days': counts['absent'],
        'half_days': counts['half_day'], 'leave_days': counts['on_leave'], 'late_marks': records.filter(is_late=True).count(),
        'sundays_worked': sundays, 'overtime_hours': round(overtime / 60, 1),
        'attendance_percent': round(float(present) * 100 / working, 1) if working else None,
    }


def _leave(employee, start: date, end: date) -> list[dict]:
    from apps.hrms.models import REQ_APPROVED, LeaveRequest
    rows = (LeaveRequest.objects.filter(employee=employee, status=REQ_APPROVED, start_date__lte=end, end_date__gte=start)
            .values('leave_type').annotate(days=Sum('total_days')).order_by('-days'))
    return [{'type': row['leave_type'], 'days': float(row['days'] or 0)} for row in rows]


def _goals(employee) -> dict:
    from apps.performance.models import Goal
    counts = Counter(Goal.objects.filter(employee=employee).values_list('status', flat=True))
    return {'total': sum(counts.values()), 'completed': counts.get('completed', 0), 'at_risk': counts.get('at_risk', 0),
            'on_track': counts.get('on_track', 0)}


def _previous(case) -> list[dict]:
    from apps.performance.models_cases import CASE_DECIDED, RATING_LABELS, ReviewCase
    rows = (ReviewCase.objects.filter(employee=case.employee, status=CASE_DECIDED).exclude(pk=case.pk)
            .select_related('decision').order_by('-created_at')[:5])
    out = []
    for row in rows:
        decision = getattr(row, 'decision', None)
        out.append({'number': row.number, 'title': row.title, 'decided_at': decision.decided_at.date().isoformat() if decision else None,
                    'rating': decision.rating if decision else None,
                    'rating_label': RATING_LABELS.get(decision.rating, '') if decision else ''})
    return out


def current_ctc(employee) -> float | None:
    from apps.payroll.models import EmployeeSalaryConfig
    config = EmployeeSalaryConfig.objects.filter(employee=employee, is_active=True).order_by('-effective_from').first()
    return float(config.annual_ctc) if config and config.annual_ctc is not None else None


def work_evidence(case, *, include_pay: bool) -> dict:
    """`include_pay` is True only for the case's Admin (see the module docstring for what it adds)."""
    employee = case.employee
    start, end = review_period(case)
    data = {
        'period': {'start': start.isoformat(), 'end': end.isoformat()},
        'joined': employee.date_of_joining.isoformat() if employee.date_of_joining else None,
        'employment_status': employee.employment_status,
        'sites': _sites(employee, start, end), 'assignments': _assignments(employee, start, end),
        'attendance': _attendance(employee, start, end), 'leave': _leave(employee, start, end),
        'goals': _goals(employee), 'previous_reviews': _previous(case) if include_pay else [],
    }
    if include_pay:
        data['current_annual_ctc'] = current_ctc(employee)
    else:  # the kind of leave can reveal health or family matters: others see only the total
        total = sum(row['days'] for row in data['leave'])
        data['leave'] = [{'type': 'Leave', 'days': total}] if total else []
    return data

"""Project shifts: assign a site's workers to shifts, and show managers who is on each shift on a day and who is free."""
from __future__ import annotations

from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q

from apps.accounts.models import AuditLog
from apps.hrms.models_project_shift import ProjectShift, ProjectShiftAssignment
from apps.hrms.services_project_sites import current_project, workers_at


class ShiftAssignmentError(Exception):
    """A shift change that cannot be made; the message is shown to the user."""


def _on(day: date) -> Q:
    return Q(effective_from__lte=day) & (Q(effective_to__isnull=True) | Q(effective_to__gte=day))


@transaction.atomic
def assign_to_shift(employees, shift: ProjectShift, effective_from: date, actor) -> int:
    """Put each employee on `shift` from `effective_from`, ending any earlier open shift the day before. Every employee
    must be working at the shift's project on that date. Choosing another shift for the very day the current one starts
    corrects that assignment: the old shift was never worked, so there is no day before to end it on."""
    if not shift.is_active:
        raise ShiftAssignmentError('This shift is no longer active.')
    changed = 0
    for employee in employees:
        site = current_project(employee, effective_from)
        if site is None or site.pk != shift.project_id:
            raise ShiftAssignmentError(f'{employee.full_name} does not work at this project on {effective_from:%d %b %Y}.')
        current = ProjectShiftAssignment.objects.select_for_update().filter(employee=employee, effective_to__isnull=True).first()
        if current and current.shift_id == shift.pk:
            continue
        if current and current.effective_from > effective_from:
            raise ShiftAssignmentError(
                f'{employee.full_name} is on the {current.shift.name} shift from {current.effective_from:%d %b %Y}. '
                'Choose that day or a later one.')
        changes = {'shift': shift.name, 'project': str(shift.project_id), 'from': effective_from.isoformat()}
        if current:
            changes['previous_shift'] = current.shift.name
        if current and current.effective_from == effective_from:
            current.shift, current.assigned_by = shift, actor
            current.save(update_fields=['shift', 'assigned_by', 'updated_at'])
        else:
            if current:
                current.effective_to = effective_from - timedelta(days=1)
                current.save(update_fields=['effective_to', 'updated_at'])
            ProjectShiftAssignment.objects.create(shift=shift, employee=employee, effective_from=effective_from, assigned_by=actor)
        AuditLog.objects.create(user=actor, action='shift_assigned', module='projects', object_id=str(employee.pk), changes=changes)
        changed += 1
    return changed


def _day_status(employee_ids, day: date) -> dict:
    """employee id -> 'on_leave' | 'absent' | 'present' | '' (no attendance yet) for one day."""
    from apps.attendance.models import AttendanceRecord
    from apps.hrms.models import LeaveRequest

    status = {employee_id: '' for employee_id in employee_ids}
    for employee_id, record_status in AttendanceRecord.objects.filter(employee_id__in=employee_ids, date=day).values_list('employee_id', 'status'):
        status[employee_id] = 'absent' if record_status == 'absent' else ('on_leave' if record_status == 'on_leave' else 'present')
    for employee_id in LeaveRequest.objects.filter(employee_id__in=employee_ids, status='approved', start_date__lte=day,
                                                   end_date__gte=day).values_list('employee_id', flat=True):
        status[employee_id] = 'on_leave'
    return status


def shift_availability(project, day: date) -> dict:
    """Each active shift with its workers on `day` (and whether they are on leave / absent / present), the site's workers
    who are on no shift that day, and how many more each shift needs."""
    site_workers = {row.employee_id: row.employee for row in workers_at(project, day)}
    shifts = list(ProjectShift.objects.filter(project=project, is_active=True))
    on_shift = {}
    for row in ProjectShiftAssignment.objects.filter(_on(day), shift__in=shifts, employee_id__in=list(site_workers)):
        on_shift[row.employee_id] = row.shift_id
    status = _day_status(list(site_workers), day)

    def person(employee_id):
        employee = site_workers[employee_id]
        return {'id': str(employee_id), 'name': employee.full_name, 'code': employee.employee_id, 'status': status.get(employee_id, '')}

    result = []
    for shift in shifts:
        members = [person(employee_id) for employee_id, shift_id in on_shift.items() if shift_id == shift.pk]
        available = sum(1 for member in members if member['status'] not in ('on_leave', 'absent'))
        result.append({
            'id': str(shift.pk), 'name': shift.name, 'start_time': shift.start_time.strftime('%H:%M'),
            'end_time': shift.end_time.strftime('%H:%M'), 'workers_needed': shift.workers_needed,
            'workers': sorted(members, key=lambda member: member['name']), 'available': available,
            'short_by': max(0, shift.workers_needed - available) if shift.workers_needed else 0,
        })
    unassigned = [person(employee_id) for employee_id in site_workers if employee_id not in on_shift]
    return {'date': day.isoformat(), 'shifts': result,
            'not_on_a_shift': sorted(unassigned, key=lambda member: member['name'])}

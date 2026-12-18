"""HR keeps the list of extra branches / project sites where a person may punch (models_punch_location). Every change is
written to the audit trail."""
from __future__ import annotations

import logging

from django.db import transaction

from apps.accounts.models import AuditLog
from apps.hrms.models_project import Project
from apps.hrms.models_punch_location import EmployeePunchLocation

logger = logging.getLogger(__name__)

MAX_LOCATIONS = 20


class PunchLocationError(Exception):
    """A request that cannot be carried out, with a message fit to show the user."""


def _row(location: EmployeePunchLocation) -> dict:
    if location.project_id:
        project = location.project
        return {'id': str(location.pk), 'kind': 'project', 'branch_id': None, 'project_id': str(project.pk),
                'name': project.name, 'code': project.code}
    branch = location.branch
    return {'id': str(location.pk), 'kind': 'branch', 'branch_id': branch.pk, 'project_id': None,
            'name': branch.branch_name, 'code': getattr(branch, 'branch_code', '') or ''}


def locations_of(employee) -> list[dict]:
    rows = EmployeePunchLocation.objects.filter(employee=employee).select_related('branch', 'project')
    return [_row(location) for location in rows]


def devices_of(employee) -> list[dict]:
    """The devices that take this person's punches today, and whether their fingerprint is registered on each."""
    from apps.attendance.models_device_enrollment import DeviceEnrollment
    from apps.attendance.services_device_locations import devices_for_employee

    enrolled = set(DeviceEnrollment.objects.filter(employee=employee, status__in=DeviceEnrollment.LIVE_STATUSES)
                   .values_list('device_id', flat=True))
    return [{'id': str(device.pk), 'code': device.code, 'name': device.name, 'match': match,
             'location': device.project.name if device.project_id else (device.branch.branch_name if device.branch_id else ''),
             'is_enrolled': device.pk in enrolled}
            for device, match in devices_for_employee(employee)]


def _clean(employee, branch_ids: list, project_ids: list) -> tuple[list, list]:
    from apps.branch.models import Branch

    branch_ids = list(dict.fromkeys(int(value) for value in branch_ids if value))
    project_ids = list(dict.fromkeys(str(value) for value in project_ids if value))
    if len(branch_ids) + len(project_ids) > MAX_LOCATIONS:
        raise PunchLocationError(f'List up to {MAX_LOCATIONS} punch locations.')
    if employee.branch_fk_id is not None and employee.branch_fk_id in branch_ids:
        raise PunchLocationError('The master branch is always a punch location; list only the other places.')
    branches = list(Branch.objects.filter(pk__in=branch_ids))
    projects = list(Project.objects.filter(pk__in=project_ids))
    if len(branches) != len(branch_ids) or len(projects) != len(project_ids):
        raise PunchLocationError('One of the chosen branches or sites no longer exists.')
    for project in projects:
        if project.status == Project.STATUS_COMPLETED:
            raise PunchLocationError(f'{project.name} is completed; nobody punches there any more.')
    return branches, projects


def set_locations(employee, branch_ids: list, project_ids: list, actor) -> list[dict]:
    """Replace the person's extra punch locations with these branches and sites."""
    branches, projects = _clean(employee, branch_ids, project_ids)
    before = [row['code'] or row['name'] for row in locations_of(employee)]
    with transaction.atomic():
        EmployeePunchLocation.objects.filter(employee=employee).delete()
        for branch in branches:
            EmployeePunchLocation.objects.create(employee=employee, branch=branch, added_by=actor)
        for project in projects:
            EmployeePunchLocation.objects.create(employee=employee, project=project, added_by=actor)
        after = [row['code'] or row['name'] for row in locations_of(employee)]
        AuditLog.objects.create(
            user=actor, action='punch_locations_update', module='employees', object_id=str(employee.pk),
            branch=employee.branch or '', changes={'employee_id': employee.employee_id, 'from': before, 'to': after},
        )
    logger.info('Punch locations of %s set by %s (%s)', employee.pk, getattr(actor, 'pk', None), len(after))
    return locations_of(employee)

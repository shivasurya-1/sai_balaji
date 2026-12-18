"""Which biometric devices a person may punch on (Sai Balaji, 17 Dec 2026).

A device punch counts when the device is at one of the person's punch locations:
  - their master branch (User.branch_fk): that branch's own devices (devices with no project);
  - their current project site (ProjectSiteAssignment on the punch date): the devices registered at that site;
  - any extra branch or site HR listed for them (hrms.EmployeePunchLocation).
`location_match` says which of these let the punch in; it is stored on the DevicePunchLog row."""
from __future__ import annotations

from datetime import date

MATCH_MASTER_BRANCH = 'master_branch'
MATCH_SITE_ASSIGNMENT = 'site_assignment'
MATCH_PUNCH_LOCATION = 'punch_location'


def _in_master_branch(employee, branch) -> bool:
    if branch is None:
        return False
    if employee.branch_fk_id is not None:
        return employee.branch_fk_id == branch.pk
    name = (employee.branch or '').strip().lower()
    return bool(name) and name == (branch.branch_name or '').strip().lower()


def _listed(employee, *, branch_id=None, project_id=None) -> bool:
    from apps.hrms.models_punch_location import EmployeePunchLocation

    rows = EmployeePunchLocation.objects.filter(employee=employee)
    if project_id is not None:
        return rows.filter(project_id=project_id).exists()
    return branch_id is not None and rows.filter(branch_id=branch_id).exists()


def location_match(employee, device, on_date: date) -> str | None:
    """Why `device` may take `employee`'s punch on `on_date` (one of the MATCH_* values), or None when it may not."""
    if device.project_id is not None:
        from apps.hrms.services_project_sites import current_project
        project = current_project(employee, on_date)
        if project is not None and project.pk == device.project_id:
            return MATCH_SITE_ASSIGNMENT
        return MATCH_PUNCH_LOCATION if _listed(employee, project_id=device.project_id) else None
    if device.branch_id is None:
        return None
    if _in_master_branch(employee, device.branch):
        return MATCH_MASTER_BRANCH
    return MATCH_PUNCH_LOCATION if _listed(employee, branch_id=device.branch_id) else None


def devices_for_employee(employee, on_date: date | None = None):
    """Active devices that accept this person's punches on `on_date` (today by default), with the reason for each:
    [(device, match), ...]. The device-enrolment screens use it to know which devices need the person's fingerprint."""
    from django.db.models import Q
    from django.utils import timezone

    from apps.attendance.models_device import AttendanceDevice
    from apps.hrms.models_punch_location import EmployeePunchLocation
    from apps.hrms.services_project_sites import current_project

    on_date = on_date or timezone.localdate()
    listed = EmployeePunchLocation.objects.filter(employee=employee)
    branch_ids = set(listed.exclude(branch=None).values_list('branch_id', flat=True))
    project_ids = set(listed.exclude(project=None).values_list('project_id', flat=True))
    if employee.branch_fk_id is not None:
        branch_ids.add(employee.branch_fk_id)
    site = current_project(employee, on_date)
    if site is not None:
        project_ids.add(site.pk)
    candidates = (AttendanceDevice.objects.filter(is_active=True)
                  .filter(Q(project_id__in=project_ids) | Q(project=None, branch_id__in=branch_ids))
                  .select_related('branch', 'project').order_by('code'))
    found = []
    for device in candidates:
        match = location_match(employee, device, on_date)
        if match is not None:
            found.append((device, match))
    return found

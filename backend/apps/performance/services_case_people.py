"""
Who Admin is most likely to ask about an employee, already named, for the "who next?" list: the employee, the reporting
manager, the manager's manager, the branch admin(s) of the employee's branch, and the in-charge of the site they work at today.
Anyone else is found with the employee search. Read-only.
"""
from __future__ import annotations

from django.db.models import Q
from django.utils import timezone

from apps.performance.models_cases import (
    ROLE_BRANCH_ADMIN, ROLE_CHOICES, ROLE_EMPLOYEE, ROLE_MANAGER, ROLE_MANAGERS_MANAGER, ROLE_SITE_IN_CHARGE,
)


def _entry(user, role: str, note: str = '') -> dict:
    return {
        'user_id': str(user.pk), 'name': user.full_name, 'employee_id': user.employee_id,
        'designation': user.designation or '', 'role': role, 'role_label': dict(ROLE_CHOICES)[role], 'note': note,
    }


def _branch_admins(employee) -> list:
    """Current holders of a branch-admin seat (can_manage_branch) in the employee's branch."""
    from apps.accounts.models import Placement
    if not employee.branch_fk_id:
        return []
    today = timezone.localdate()
    placements = (Placement.objects
                  .filter(position__branch_id=employee.branch_fk_id, position__can_manage_branch=True, position__is_active=True,
                          effective_from__lte=today)
                  .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=today))
                  .select_related('employee'))
    return [placement.employee for placement in placements if placement.employee.is_active]


def _site_in_charge(employee):
    """The project manager of the site the employee works at today, with the site's name."""
    from apps.hrms.models_project import ProjectSiteAssignment
    today = timezone.localdate()
    assignment = (ProjectSiteAssignment.objects
                  .filter(employee=employee, effective_from__lte=today)
                  .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=today))
                  .select_related('project__project_manager').order_by('-effective_from').first())
    if assignment is None or assignment.project.project_manager is None:
        return None, ''
    return assignment.project.project_manager, assignment.project.name


def suggested_people(employee) -> list[dict]:
    """The likely people to ask, in the order the card shows them; each person appears once, inactive people never."""
    out, seen = [], set()

    def add(user, role, note=''):
        if user is not None and user.is_active and user.pk not in seen:
            seen.add(user.pk)
            out.append(_entry(user, role, note))

    add(employee, ROLE_EMPLOYEE, 'Their own view of their work')
    manager = employee.reporting_manager or employee.reporting_approver
    add(manager, ROLE_MANAGER)
    if manager is not None:
        add(manager.reporting_manager or manager.reporting_approver, ROLE_MANAGERS_MANAGER)
    for branch_admin in _branch_admins(employee):
        add(branch_admin, ROLE_BRANCH_ADMIN, employee.branch or '')
    in_charge, site = _site_in_charge(employee)
    add(in_charge, ROLE_SITE_IN_CHARGE, site)
    return out

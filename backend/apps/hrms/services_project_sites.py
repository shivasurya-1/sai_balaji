"""Assigning workers to project sites and moving them between sites, keeping the full history (see models_project)."""
from __future__ import annotations

import logging
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q, QuerySet

from apps.accounts.models import AuditLog
from apps.hrms.models_project import Project, ProjectSiteAssignment

logger = logging.getLogger(__name__)


class SiteAssignmentError(Exception):
    """A request that cannot be carried out, with a message fit to show the user."""


def assignments_on(on: date) -> 'Q':
    return Q(effective_from__lte=on) & (Q(effective_to__isnull=True) | Q(effective_to__gte=on))


def current_assignment(employee, on: date | None = None) -> ProjectSiteAssignment | None:
    on = on or date.today()
    return (
        ProjectSiteAssignment.objects.select_related('project')
        .filter(assignments_on(on), employee=employee).first()
    )


def current_project(employee, on: date | None = None) -> Project | None:
    assignment = current_assignment(employee, on)
    return assignment.project if assignment else None


def workers_at(project: Project, on: date | None = None) -> QuerySet:
    on = on or date.today()
    return ProjectSiteAssignment.objects.select_related('employee').filter(assignments_on(on), project=project)


def check_project_open(project: Project, effective_from: date) -> None:
    if project.status == Project.STATUS_COMPLETED:
        raise SiteAssignmentError(f'{project.name} is completed; workers can no longer be assigned to it.')
    if effective_from < project.start_date:
        raise SiteAssignmentError(f'{project.name} starts on {project.start_date}; the assignment cannot start earlier.')
    if project.end_date and effective_from > project.end_date:
        raise SiteAssignmentError(f'{project.name} ended on {project.end_date}; the assignment cannot start later.')


def is_already_at(latest: ProjectSiteAssignment | None, project: Project) -> bool:
    return latest is not None and latest.effective_to is None and latest.project_id == project.id


def start_date_problem(employee, latest: ProjectSiteAssignment | None, effective_from: date) -> str:
    """Why `employee` cannot start at a new site on this date, or '' when they can."""
    if latest is not None and latest.effective_from >= effective_from:
        return f'{employee.full_name} has an assignment starting {latest.effective_from}; a new one must start after it.'
    return ''


def _assign_one(employee, project: Project, effective_from: date, actor, reason: str) -> ProjectSiteAssignment | None:
    """Move one worker to `project` from `effective_from`. Returns None when they are already there."""
    latest = (
        ProjectSiteAssignment.objects.select_for_update()
        .filter(employee=employee).order_by('-effective_from').first()
    )
    if is_already_at(latest, project):
        return None
    if problem := start_date_problem(employee, latest, effective_from):
        raise SiteAssignmentError(problem)
    if latest is not None and (latest.effective_to is None or latest.effective_to >= effective_from):
        latest.effective_to = effective_from - timedelta(days=1)
        latest.save(update_fields=['effective_to', 'updated_at'])
    return ProjectSiteAssignment.objects.create(
        project=project, employee=employee, effective_from=effective_from, reason=reason, assigned_by=actor,
    )


def assign_to_project(employees, project: Project, effective_from: date, actor, reason: str = '') -> list:
    """Assign (or transfer) every worker in `employees` to `project` from `effective_from`, all or nothing.
    A worker's previous site is closed the day before. Workers already at this project are left as they are."""
    check_project_open(project, effective_from)
    created = []
    with transaction.atomic():
        for employee in employees:
            assignment = _assign_one(employee, project, effective_from, actor, reason)
            if assignment is not None:
                created.append(assignment)
        if created:
            AuditLog.objects.create(
                user=actor, action='project_site_assign', module='projects', object_id=str(project.id),
                changes={
                    'project': project.code, 'effective_from': str(effective_from), 'reason': reason,
                    'employees': [a.employee.employee_id for a in created],
                },
            )
    logger.info('%s worker(s) assigned to project %s from %s', len(created), project.code, effective_from)
    return created


def end_assignment(employee, last_day: date, actor) -> ProjectSiteAssignment:
    """Take a worker off their current site after `last_day` (for example when they leave or go back to the office)."""
    with transaction.atomic():
        open_row = ProjectSiteAssignment.objects.select_for_update().filter(employee=employee, effective_to__isnull=True).first()
        if open_row is None:
            raise SiteAssignmentError(f'{employee.full_name} is not assigned to any project.')
        if last_day < open_row.effective_from:
            raise SiteAssignmentError(f'The last day cannot be before the assignment started ({open_row.effective_from}).')
        open_row.effective_to = last_day
        open_row.save(update_fields=['effective_to', 'updated_at'])
        AuditLog.objects.create(
            user=actor, action='project_site_end', module='projects', object_id=str(open_row.project_id),
            changes={'employee': employee.employee_id, 'last_day': str(last_day)},
        )
    return open_row


def projects_visible_to(user) -> QuerySet:
    """Projects `user` may see: every project for an admin (settings.edit) or superuser; otherwise the projects of their
    own branch, plus any project they manage. Someone with no branch sees only the projects they manage."""
    from core.access import branch_ids_in_scope, sees_all_branches
    from core.permissions import has_perm

    projects = Project.objects.select_related('branch', 'project_manager')
    if sees_all_branches(user):
        return projects
    own_branch = (getattr(user, 'branch', '') or '').strip()
    scope = Q(project_manager=user)
    if own_branch and (has_perm(user, 'projects.view') or has_perm(user, 'projects.manage')):
        scope |= Q(branch__branch_name__iexact=own_branch) | Q(branch_id__in=branch_ids_in_scope(user) or [])
    return projects.filter(scope)


def headcounts(project_ids, on: date | None = None) -> dict:
    from django.db.models import Count

    on = on or date.today()
    rows = (
        ProjectSiteAssignment.objects.filter(assignments_on(on), project_id__in=list(project_ids))
        .values('project_id').annotate(total=Count('id'))
    )
    return {row['project_id']: row['total'] for row in rows}

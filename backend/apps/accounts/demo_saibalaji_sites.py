"""
Project sites for `seed_saibalaji_branches`. A project is a LOCATION where work happens: each ongoing project in
`current_projects` becomes an org unit under its branch's "Projects" unit, staffed by a site crew (an in-charge, one engineer
per trade in the project's scope, a supervisor and electricians). Completed projects are kept as project records only.

Also the reset: removes everything the seed made (people coded SB-<branch><nnn>, their seats, the branch units, the seeded
project records) so the seed can be run again from a clean slate. The de-identified roster (codes SB0001...) is never touched.
"""
from __future__ import annotations

import logging
from datetime import date

from django.db import transaction
from django.db.models import Q

from apps.accounts.models import OrgUnit, Placement, Position, User
from apps.branch.models import Branch
from apps.hrms.models_project import Project, ProjectSiteAssignment

logger = logging.getLogger(__name__)

SEED_CODE_PREFIX = 'SB-'
PROJECT_START = date(2025, 4, 1)
COMPLETED_END = date(2026, 3, 31)


def site_path(project_name: str) -> str:
    return f'Projects > {project_name}'


def project_of(path: str) -> str | None:
    """The project name a plan row belongs to, from its unit path ('Projects > <name>'), else None."""
    return path.split(' > ', 1)[1] if path.startswith('Projects > ') else None


def ongoing(spec: dict, branch_name: str) -> list:
    return [p for p in spec['current_projects'] if p['branch'] == branch_name and p['status'] == 'ongoing']


def ensure_site_units(root: OrgUnit, projects: list) -> None:
    """One unit per ongoing project, under the branch's 'Projects' unit (created if the branch has none yet)."""
    if not projects:
        return
    parent = OrgUnit.objects.get_or_create(parent=root, name='Projects', defaults=dict(is_department_level=True))[0]
    for project in projects:
        OrgUnit.objects.get_or_create(parent=parent, name=project['name'])


def site_rows(projects: list, crew: dict) -> list:
    """Plan rows ([title, path, preset, filled, vacant, ctc]) for the crew of every ongoing project."""
    rows = []
    for project in projects:
        path = site_path(project['name'])
        lead = crew['lead']
        rows.append([lead[0], path, lead[1], lead[2], lead[3], lead[4]])
        for trade in project['scope']:
            title, filled, vacant, ctc = crew['disciplines'][trade]
            rows.append([title, path, 'Employee', filled, vacant, ctc])
        rows.extend([title, path, preset, filled, vacant, ctc] for title, preset, filled, vacant, ctc in crew['crew'])
    return rows


def ensure_current_projects(spec: dict, branch: Branch, prefix: str, actor) -> dict:
    """{project name: Project} for the branch's current projects; completed ones are stored as completed."""
    out = {}
    mine = [p for p in spec['current_projects'] if p['branch'] == branch.branch_name]
    for index, item in enumerate(mine, start=1):
        is_done = item['status'] == 'completed'
        project, _ = Project.objects.get_or_create(code=f'{prefix}-P{index:02d}', defaults=dict(
            name=item['name'], branch=branch, start_date=PROJECT_START, end_date=COMPLETED_END if is_done else None,
            status=Project.STATUS_COMPLETED if is_done else Project.STATUS_ACTIVE,
            site_address=f"{item['name']}, {item['city']}" + (f" (client: {item['client']})" if item['client'] else ''),
            created_by=actor))
        out[item['name']] = project
    return out


def set_site_managers(people: list) -> None:
    """Each site's crew reports to its in-charge; the in-charge (and in-charges' peers) report to the Projects Head, else
    the branch head. Everyone else in the branch reports to the branch head."""
    head = next((u for u, row in people if row[2] == 'Branch Admin'), None)
    projects_head = next((u for u, row in people if row[1] == 'Projects' and row[2] == 'Project Manager'), None)
    leads = {row[1]: u for u, row in people if project_of(row[1]) and row[2] == 'Project Manager'}
    for user, row in people:
        if row[2] in ('Branch Admin', 'Head Office HR', 'Admin', 'Regional Admin'):
            continue
        if project_of(row[1]):
            boss = (projects_head or head) if row[2] == 'Project Manager' else leads.get(row[1])
        else:
            boss = head
        if boss is not None and boss.pk != user.pk:
            User.objects.filter(pk=user.pk).update(reporting_manager=boss)


def assign_sites(people: list, site_projects: dict, pool_projects: list, actor) -> int:
    """Site crews go to their own project; the branch's Site Execution pool is spread over its ongoing projects. The portfolio
    records are completed, so a branch with no ongoing work keeps its pool unassigned."""
    from apps.hrms.services_project_sites import assign_to_project
    pool = [u for u, row in people if row[1] == 'Site Execution']
    targets = list(site_projects.values()) or pool_projects
    assigned = 0
    for user, row in people:
        project = site_projects.get(project_of(row[1]) or '')
        if project is None and user in pool and targets:
            project = targets[pool.index(user) % len(targets)]
        if project is not None and project.status != Project.STATUS_COMPLETED:
            assign_to_project([user], project, max(PROJECT_START, user.date_of_joining), actor, reason='Demo seed')
            assigned += 1
    return assigned


# ── reset ─────────────────────────────────────────────────────────────────────
def _subtree_leaf_first(root: OrgUnit) -> list:
    levels, frontier = [[root.pk]], [root.pk]
    while frontier:
        frontier = list(OrgUnit.objects.filter(parent_id__in=frontier).values_list('pk', flat=True))
        if frontier:
            levels.append(frontier)
    return [pk for level in reversed(levels) for pk in level]


@transaction.atomic
def reset(spec: dict) -> dict:
    """Remove what the seed made. Branch rows stay (the structure seed reuses them); their units are rebuilt."""
    from apps.attendance.models import EmployeeWeeklyOffAssignment
    from apps.payroll.models import EmployeeSalaryConfig
    people = User.objects.filter(employee_id__startswith=SEED_CODE_PREFIX)
    by_prefix = Q()
    for branch_spec in spec['branches'].values():  # startswith takes one string, so OR the prefixes together
        by_prefix |= Q(code__startswith=f"{branch_spec['project_prefix']}-")
    projects = Project.objects.filter(by_prefix) if by_prefix else Project.objects.none()
    ProjectSiteAssignment.objects.filter(employee__in=people).delete()
    Placement.objects.filter(employee__in=people).delete()
    EmployeeSalaryConfig.objects.filter(employee__in=people).delete()
    EmployeeWeeklyOffAssignment.objects.filter(employee__in=people).delete()
    counts = {'projects': projects.count(), 'people': people.count()}
    projects.delete()
    User.objects.filter(reporting_manager__in=people).update(reporting_manager=None)
    people.delete()
    group = OrgUnit.objects.filter(name='Sai Balaji Group', parent=None).first()
    unit_ids = []
    for name, branch_spec in spec['branches'].items():
        root = OrgUnit.objects.filter(parent=group, name=branch_spec.get('unit') or name).first()
        if root is None:
            continue
        subtree = _subtree_leaf_first(root)
        if branch_spec.get('unit'):  # an existing (roster) unit: only the seeded seats and site units go
            titles = [row[0] for row in spec['plans'][branch_spec['plan']]]
            Position.objects.filter(org_unit_id__in=subtree, placements__isnull=True, title__in=titles).delete()
            sites = OrgUnit.objects.filter(parent__parent=root, parent__name='Projects',
                                           name__in=[p['name'] for p in spec['current_projects']])
            unit_ids += _subtree_leaf_first_many(sites)
        else:
            unit_ids += subtree
    counts['positions'] = Position.objects.filter(org_unit_id__in=unit_ids).delete()[0]
    for pk in unit_ids:
        OrgUnit.objects.filter(pk=pk).delete()
    counts['units'] = len(unit_ids)
    logger.info('Reset Sai Balaji branch seed: %s', counts)
    return counts


def _subtree_leaf_first_many(units) -> list:
    return [pk for unit in units for pk in _subtree_leaf_first(unit)]

"""
Builders for `seed_saibalaji_branches`: the Sai Balaji branches outside the roster (Bengaluru, Mumbai, Pune, the Power
Control LLP unit; Visakhapatnam and Gurugram are Head Office project sites) plus the head-office payroll seats, from seed_data/saibalaji_branches_demo.json.
Project sites (a project is a location) are in demo_saibalaji_sites.

DEMO DATA ONLY. Every person is invented (@example.com, codes SB-<branch><nnn>). Real project names (the client's list and
the public portfolio) are given only to these invented people, never to people from the de-identified client roster.
Everything is matched before it is created, so a rerun creates nothing twice.
"""
from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path

from django.utils import timezone

from apps.accounts import demo_saibalaji as sb
from apps.accounts.models import OrgUnit, PermissionTemplate, Position, User
from apps.accounts.services_placement import assign_position
from apps.branch.models import Branch, Region
from apps.hrms.models_project import Project
from apps.payroll.models import EmployeeSalaryConfig

logger = logging.getLogger(__name__)

DATA_FILE = Path(__file__).resolve().parent / 'seed_data' / 'saibalaji_branches_demo.json'
GROUP_UNIT = 'Sai Balaji Group'
PROJECT_START = date(2025, 4, 1)
PORTFOLIO_END = date(2026, 3, 31)


def load_spec() -> dict:
    return json.loads(DATA_FILE.read_text(encoding='utf-8'))


# ── structure ─────────────────────────────────────────────────────────────────
def ensure_regions(spec: dict) -> None:
    """Each branch gets the region of its state (the roster's Telangana region already exists as code TS)."""
    for branch_name, (code, name) in spec['regions'].items():
        region = Region.objects.get_or_create(code=code, defaults=dict(name=name))[0]
        Branch.objects.filter(branch_name=branch_name, region__isnull=True).update(region=region)


def branch_unit(branch_name: str, unit_name: str | None = None) -> OrgUnit:
    group = OrgUnit.objects.get(name=GROUP_UNIT, parent=None)
    return OrgUnit.objects.get(parent=group, name=unit_name or branch_name)


def unit_at(root: OrgUnit, path: str) -> OrgUnit:
    unit = root
    # ' > ' separates levels: unit names themselves may contain '/' (e.g. "ELV / Low Current").
    for name in filter(None, (part.strip() for part in path.split('>'))):
        unit = OrgUnit.objects.get(parent=unit, name=name)
    return unit


def ensure_seats(unit: OrgUnit, branch: Branch, row: list, scope: str) -> list:
    """The row's seats in this unit (filled + vacant), created when missing; existing ones are reused in creation order."""
    title, _path, preset, filled, vacant, _ctc = row
    seats = list(Position.objects.filter(org_unit=unit, branch=branch, title=title).order_by('created_at'))
    template = PermissionTemplate.objects.filter(name=preset).first()
    while len(seats) < filled + vacant:
        seat = Position.objects.create(
            org_unit=unit, branch=branch, title=title, grade='L1',
            # One chief per unit (DB constraint): the branch head, unless the unit already has one.
            is_chief=preset == 'Branch Admin' and not Position.objects.filter(org_unit=unit, is_chief=True).exists(),
            can_manage_team=preset in ('Branch Admin', 'Project Manager'), can_manage_branch=preset == 'Branch Admin',
            # Monthly CTC 0 = a W-coded site worker: attendance only, paid outside the app.
            exclude_from_payroll=not _ctc, data_scope=scope)
        if template is not None:
            from apps.accounts.services_permission_templates import apply_template
            apply_template(template, [seat], None)
        seats.append(seat)
    return seats


# ── people ────────────────────────────────────────────────────────────────────
class NamePicker:
    """Deterministic invented names: the n-th person of a pool always gets the same name."""

    def __init__(self, pools: dict):
        self.pools = pools

    def pick(self, pool: str, index: int) -> tuple[str, str]:
        first, last = self.pools[pool]['first'], self.pools[pool]['last']
        return first[index % len(first)], last[(index * 3 + index // len(first)) % len(last)]


def joining_date(index: int) -> date:
    return date(2019 + index % 6, 1 + (index * 5) % 12, 1 + (index * 7) % 27)


def ensure_person(code: str, name: tuple, branch: Branch, seat: Position, monthly_ctc: int, password: str,
                  structure, policy) -> tuple[User, bool]:
    """The invented person holding `seat`; created (with salary and weekly off) only when the code is new."""
    user = User.objects.filter(employee_id=code).first()
    if user is not None:
        return user, False
    first, last = name
    joined = joining_date(int(code[-3:]))
    user = User.objects.create_user(
        email=f'{first}.{last}.{code}{sb.EMAIL_SUFFIX}'.replace(' ', '').lower(), password=password,
        full_name=f'{first} {last}', employee_id=code, date_of_joining=joined, branch=branch.branch_name,
        branch_fk_id=branch.pk, employee_type='Permanent', work_location=branch.address, must_change_password=False,
        onboarding_status=User.ONBOARDING_COMPLETE, assessment_status=User.ASSESSMENT_COMPLETE,
    )
    User.objects.filter(pk=user.pk).update(account_activated_at=timezone.now())  # payroll counts activated accounts only
    assign_position(user, seat, effective_from=joined)
    if monthly_ctc:  # W-coded site workers (CTC 0) are paid outside the app: no salary set up
        EmployeeSalaryConfig.objects.create(
            employee=user, annual_ctc=monthly_ctc * 12, salary_structure=structure, effective_from=min(joined, date(2026, 4, 1)),
            reason=EmployeeSalaryConfig.REASON_INITIAL, pf_mode=EmployeeSalaryConfig.PF_MODE_CAPPED,
            esi_mode=EmployeeSalaryConfig.ESI_MODE_STATE)
    from apps.attendance.services_hr import bulk_assign_weekly_off
    bulk_assign_weekly_off([code], policy, joined)
    return user, True


# ── projects ──────────────────────────────────────────────────────────────────
def ensure_portfolio_projects(branch: Branch, prefix: str, names: list, actor) -> list:
    """The public portfolio (saibalajiinfra.com) as project records of the branch. These are past work, so they are stored as
    Completed: nobody can be assigned to them and they need no Project Manager."""
    projects = []
    for index, name in enumerate(names, start=1):
        project, _ = Project.objects.get_or_create(code=f'{prefix}-{index:02d}', defaults=dict(
            name=name, branch=branch, start_date=PROJECT_START, end_date=PORTFOLIO_END, status=Project.STATUS_COMPLETED,
            site_address=f'{name}, {branch.city.name if branch.city_id else branch.address}', created_by=actor))
        projects.append(project)
    return projects


# ── SRIA clean-up ─────────────────────────────────────────────────────────────
def sria_tree() -> tuple[list, list]:
    """(units leaf-first, positions) of the vacant SRIA demo tree that migration 0116 seeded; empty when it is gone."""
    root = OrgUnit.objects.filter(name='SRIA', parent=None).first()
    if root is None:
        return [], []
    levels, frontier = [[root.pk]], [root.pk]
    while frontier:
        frontier = list(OrgUnit.objects.filter(parent_id__in=frontier).values_list('pk', flat=True))
        if frontier:
            levels.append(frontier)
    unit_ids = [pk for level in reversed(levels) for pk in level]
    return unit_ids, list(Position.objects.filter(org_unit_id__in=unit_ids).values_list('pk', flat=True))


def remove_sria() -> tuple[int, int]:
    """Deletes the SRIA tree. Refuses (raises) when anyone was ever placed in one of its seats."""
    from apps.accounts.models import Placement
    unit_ids, position_ids = sria_tree()
    if Placement.objects.filter(position_id__in=position_ids).exists():
        raise ValueError('SRIA has placements (current or past); not deleting. Move those people first.')
    Position.objects.filter(pk__in=position_ids).delete()
    for pk in unit_ids:  # leaf-first, so no unit is deleted while it still has children
        OrgUnit.objects.filter(pk=pk).delete()
    logger.info('Removed SRIA demo tree: %s units, %s positions', len(unit_ids), len(position_ids))
    return len(unit_ids), len(position_ids)

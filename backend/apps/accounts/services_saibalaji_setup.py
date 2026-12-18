"""
Builds the Sai Balaji STRUCTURE on a live installation from seed_data/saibalaji_production.json (see the command
`setup_saibalaji`): regions, branches, org units with their vacant seats, projects, leave rules, active leave types,
approval rules, role presets and approval groups (services_saibalaji_approvals_setup). It never creates, edits or
removes a person, a placement, a salary or a site assignment.

Every step is idempotent and matched on a natural key (region code, branch code, unit name under its parent, seat title and
role inside a unit, project code, workflow type), so running it again only adds what is missing and re-applies the rules.
Seats are only ever ADDED up to the file's count: an extra or filled seat is never removed.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from django.db import transaction

from apps.accounts import services_saibalaji_approvals_setup as approvals_setup

DATA_FILE = Path(__file__).resolve().parent / 'seed_data' / 'saibalaji_production.json'


class SetupError(Exception):
    """The data file asks for something this installation cannot provide (an unknown state, role or branch)."""


@dataclass
class SetupReport:
    created: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    def add(self, kind: str, count: int = 1) -> None:
        self.created[kind] = self.created.get(kind, 0) + count

    def lines(self) -> list[str]:
        made = [f'{kind}: {count} created' for kind, count in sorted(self.created.items())] or ['nothing new to create']
        return made + self.notes


def load(path: Path | str = DATA_FILE) -> dict:
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)


# ── company, regions, branches ────────────────────────────────────────────────
def ensure_company(name: str, report: SetupReport) -> None:
    from apps.accounts.models import Company

    company = Company.objects.first()
    if company is None:
        Company.objects.create(company_name=name)
        report.add('company')
    elif not (company.company_name or '').strip():
        company.company_name = name
        company.save(update_fields=['company_name'])


def ensure_regions(rows: list, report: SetupReport) -> None:
    from apps.branch.models import Region

    for row in rows:
        _, created = Region.objects.get_or_create(code=row['code'], defaults={'name': row['name']})
        if created:
            report.add('regions')


def _state_and_city(state_name: str, city_name: str):
    from apps.branch.models import City, State

    state = State.objects.filter(name__iexact=state_name).first()
    if state is None:
        raise SetupError(f'State "{state_name}" is not in the State list; run the migrations first or fix the data file.')
    city = City.objects.filter(state=state, name__iexact=city_name).first() or City.objects.create(state=state, name=city_name)
    return state, city


def ensure_branches(rows: list, report: SetupReport) -> dict:
    from apps.branch.models import Branch, Region

    branches = {}
    for row in rows:
        branch = Branch.objects.filter(branch_code=row['code']).first()
        if branch is None:
            state, city = _state_and_city(row['state'], row['city'])
            branch = Branch.objects.create(
                branch_code=row['code'], branch_name=row['name'], address=row['address'], state=state, city=city,
                region=Region.objects.filter(code=row.get('region') or '').first(),
                is_headquarter=bool(row.get('is_headquarter')), status=Branch.STATUS_ACTIVE,
            )
            report.add('branches')
        branches[row['code']] = branch
    return branches


# ── org units and seats ───────────────────────────────────────────────────────
def _designation(name: str, cache: dict):
    """The master Designation with this name (case ignored), added with a free code when missing (as migration 0238)."""
    from apps.accounts.models_org_masters import Designation

    key = name.strip().lower()
    if key not in cache:
        found = Designation.objects.filter(name__iexact=name.strip()).order_by('-is_active', 'created_at').first()
        if found is None:
            base = (re.sub(r'[^A-Za-z0-9]+', '_', name.strip().upper()).strip('_') or 'DESIG')[:50]
            code, suffix = base, 2
            while Designation.objects.filter(code__iexact=code).exists():
                tail = f'_{suffix}'
                code, suffix = base[:50 - len(tail)] + tail, suffix + 1
            found = Designation.objects.create(code=code, name=name.strip()[:150])
        cache[key] = found
    return cache[key]


def _ensure_seats(unit, row: dict, branches: dict, caches: dict, report: SetupReport) -> None:
    from apps.accounts.models import PermissionTemplate, Position
    from apps.accounts.services_permission_templates import apply_template

    role = row.get('role') or ''
    template = None
    if role:
        template = caches['roles'].get(role) or PermissionTemplate.objects.filter(name=role).first()
        if template is None:
            raise SetupError(f'Role "{role}" does not exist; run the migrations first (they create the role presets).')
        caches['roles'][role] = template
    branch = branches.get(row.get('branch') or '')
    # A title can appear in several rows of one unit that differ only in scope, branch or flags: count each row's own seats.
    existing = Position.objects.filter(
        org_unit=unit, title=row['title'], is_active=True, permission_template=template, branch=branch,
        data_scope=row.get('scope') or 'default', is_chief=bool(row.get('is_chief')),
        can_manage_team=bool(row.get('manages_team')), can_manage_branch=bool(row.get('manages_branch')),
        exclude_from_payroll=bool(row.get('exclude_from_payroll')),
    )
    missing = int(row['count']) - existing.count()
    designation = _designation(row.get('designation') or row['title'], caches['designations'])
    for _ in range(max(missing, 0)):
        is_chief = bool(row.get('is_chief'))
        if is_chief and Position.objects.filter(org_unit=unit, is_chief=True).exists():
            raise SetupError(f'"{unit.name}" already has a chief seat; the file asks for "{row["title"]}" as its chief.')
        seat = Position.objects.create(
            org_unit=unit, branch=branch, title=row['title'], designation_ref=designation, is_chief=is_chief,
            exclude_from_payroll=bool(row.get('exclude_from_payroll')),
        )
        if template is not None:
            apply_template(template, [seat], None)
        # The role sets default flags and scope; the seat's own (e.g. Head Office HR at company scope) win.
        seat.data_scope = row.get('scope') or 'default'
        seat.can_manage_team = bool(row.get('manages_team'))
        seat.can_manage_branch = bool(row.get('manages_branch'))
        seat.save(update_fields=['data_scope', 'can_manage_team', 'can_manage_branch', 'updated_at'])
        report.add('seats')


def ensure_units(nodes: list, parent, branches: dict, caches: dict, report: SetupReport) -> None:
    from apps.accounts.models import OrgUnit

    for node in nodes:
        unit = OrgUnit.objects.filter(parent=parent, name=node['name']).first()
        if unit is None:
            unit = OrgUnit.objects.create(
                parent=parent, name=node['name'], code=node.get('code', ''),
                is_department_level=bool(node.get('is_department')),
            )
            report.add('org units')
        elif not unit.is_active:
            report.notes.append(f'Org unit "{unit.name}" exists but is switched off; left as it is.')
        for row in node.get('seats', []):
            _ensure_seats(unit, row, branches, caches, report)
        ensure_units(node.get('children', []), unit, branches, caches, report)


# ── projects and rules ────────────────────────────────────────────────────────
def ensure_projects(rows: list, branches: dict, report: SetupReport) -> None:
    from apps.hrms.models_project import Project

    for row in rows:
        if Project.objects.filter(code=row['code']).exists():
            continue
        branch = branches.get(row['branch'])
        if branch is None:
            raise SetupError(f'Project {row["code"]} names branch "{row["branch"]}", which is not in the branches list.')
        Project.objects.create(
            code=row['code'], name=row['name'], branch=branch, site_address=row.get('site_address', ''),
            start_date=date.fromisoformat(row['start_date']),
            end_date=date.fromisoformat(row['end_date']) if row.get('end_date') else None,
            status=row.get('status') or Project.STATUS_ACTIVE,
        )
        report.add('projects')


def apply_leave_setup(rules: dict, active_types: list, report: SetupReport) -> None:
    from apps.hrms.models import LeavePolicy
    from apps.hrms.models_leave_rules import LeaveRuleSettings

    settings_row = LeaveRuleSettings.objects.first() or LeaveRuleSettings()
    for name, value in rules.items():
        setattr(settings_row, name, value)
    settings_row.save()
    wanted = set(active_types)
    missing = wanted - set(LeavePolicy.objects.values_list('leave_type', flat=True))
    if missing:
        report.notes.append(f'Leave types not found (create them in Settings > Leave Policy): {", ".join(sorted(missing))}.')
    LeavePolicy.objects.filter(leave_type__in=wanted).update(is_active=True)
    off = LeavePolicy.objects.exclude(leave_type__in=wanted).filter(is_active=True).update(is_active=False)
    if off:
        report.notes.append(f'{off} other leave type(s) switched off.')


def apply_approval_rules(rows: list) -> None:
    from apps.accounts.models import ApprovalWorkflowRule

    for row in rows:
        ApprovalWorkflowRule.objects.update_or_create(
            workflow_type=row['workflow'], defaults={'l1_approver_kind': row.get('l1', ''), 'l2_approver_kind': row.get('l2', '')},
        )


def run(data: dict) -> SetupReport:
    """Build everything in one transaction: a failure part-way leaves the installation as it was."""
    report = SetupReport()
    with transaction.atomic():
        ensure_company(data['company_name'], report)
        ensure_regions(data.get('regions', []), report)
        branches = ensure_branches(data.get('branches', []), report)
        # Role presets first: the seats below and the approval groups refer to them by name.
        approvals_setup.ensure_role_presets(data.get('role_presets', []), report)
        ensure_units(data.get('org_units', []), None, branches, {'roles': {}, 'designations': {}}, report)
        ensure_projects(data.get('projects', []), branches, report)
        apply_leave_setup(data.get('leave_rules', {}), data.get('active_leave_types', []), report)
        apply_approval_rules(data.get('approval_rules', []))
        approvals_setup.ensure_approval_groups(data.get('approval_groups', []), data.get('approval_fallback_role', ''), report)
    return report

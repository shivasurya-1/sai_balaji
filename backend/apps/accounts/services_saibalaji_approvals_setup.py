"""
The Sai Balaji role presets and approval groups, built from seed_data/saibalaji_production.json by `setup_saibalaji`
(see services_saibalaji_setup.run). Everything here is DATA an admin can change afterwards:

  * role_presets - mode 'create' adds a preset that is missing (an existing one is left exactly as it is); mode 'add'
    adds permissions to an existing preset (never removes one) and re-applies it to the seats linked to it.
  * approval_groups - each group is created with its levels only when no group of that name exists, so changes made in
    Settings > Approval rules survive a re-run. approval_fallback_role is set only while no fallback is chosen.

References are by natural key: role preset name, org unit path ('Parent/Child'), seat 'unit path|title', branch code and
project code. A reference that does not resolve stops the run (SetupError) and nothing is saved.
"""
from __future__ import annotations

from django.db import transaction

from apps.accounts.models import OrgUnit, Permission, PermissionTemplate, Position
from apps.accounts.models_approval_groups import ApprovalGroup, ApprovalGroupLevel, ApprovalRoutingSettings


def _error(message: str):
    from apps.accounts.services_saibalaji_setup import SetupError
    return SetupError(message)


def ensure_role_presets(rows: list, report) -> None:
    from apps.accounts.services_permission_templates import sync_linked_positions

    for row in rows:
        wanted = list(Permission.objects.filter(codename__in=row['permissions']))
        missing = set(row['permissions']) - {p.codename for p in wanted}
        if missing:
            report.notes.append(f'Role "{row["name"]}": unknown permission(s) skipped: {", ".join(sorted(missing))}.')
        template = PermissionTemplate.objects.filter(name=row['name']).first()
        if template is None:
            if row.get('mode') == 'add':
                raise _error(f'Role "{row["name"]}" does not exist; run the migrations first (they create the role presets).')
            template = PermissionTemplate.objects.create(
                name=row['name'], description=row.get('description', ''), data_scope=row.get('data_scope', 'default'),
                can_manage_team=bool(row.get('can_manage_team')), can_manage_branch=bool(row.get('can_manage_branch')),
            )
            template.permissions.set(wanted)
            report.add('role presets')
            continue
        if row.get('mode') != 'add':
            continue
        have = set(template.permissions.values_list('pk', flat=True))
        new = [p for p in wanted if p.pk not in have]
        if new:
            template.permissions.add(*new)
            sync_linked_positions(template, None)
            report.notes.append(f'Role "{template.name}": {len(new)} permission(s) added.')


def _unit(path: str) -> OrgUnit:
    unit = None
    for name in path.split('/'):
        unit = OrgUnit.objects.filter(parent=unit, name=name).first()
        if unit is None:
            raise _error(f'Org unit "{path}" was not found.')
    return unit


def _seat(ref: str) -> Position:
    path, title = ref.split('|', 1)
    seat = Position.objects.filter(org_unit=_unit(path), title=title, is_active=True).order_by('created_at').first()
    if seat is None:
        raise _error(f'Seat "{title}" in "{path}" was not found.')
    return seat


def _template(name: str) -> PermissionTemplate:
    template = PermissionTemplate.objects.filter(name=name).first()
    if template is None:
        raise _error(f'Role "{name}" was not found.')
    return template


def _level_fields(spec: dict) -> dict:
    kind = spec['kind']
    fields = {'approver_kind': kind, 'is_inform_only': bool(spec.get('inform'))}
    if kind == ApprovalGroupLevel.KIND_SEAT:
        fields['approver_position'] = _seat(spec['seat'])
    elif kind in (ApprovalGroupLevel.KIND_ROLE_ANY, ApprovalGroupLevel.KIND_ROLE_BRANCH):
        fields['approver_template'] = _template(spec['role'])
    elif kind == ApprovalGroupLevel.KIND_PERSON:
        raise _error('The setup file cannot name a person; choose people in Settings > Approval rules.')
    return fields


def _create_group(row: dict) -> ApprovalGroup:
    from apps.branch.models import Branch
    from apps.hrms.models_project import Project

    group = ApprovalGroup.objects.create(
        name=row['name'], description=row.get('description', ''), priority=row.get('priority', 100),
        branch_kind=row.get('branch_kind', ''), chief_filter=row.get('chief', ''), site_filter=row.get('site_filter', ''),
    )
    branches = list(Branch.objects.filter(branch_code__in=row.get('branches', [])))
    sites = list(Project.objects.filter(code__in=row.get('sites', [])))
    if len(branches) != len(row.get('branches', [])) or len(sites) != len(row.get('sites', [])):
        raise _error(f'Approval group "{row["name"]}" names a branch or site that does not exist.')
    group.branches.set(branches)
    group.sites.set(sites)
    group.role_templates.set([_template(name) for name in row.get('roles', [])])
    group.org_units.set([_unit(path) for path in row.get('org_units', [])])
    for workflow, levels in row.get('levels', {}).items():
        for number, spec in enumerate(levels, start=1):
            ApprovalGroupLevel.objects.create(group=group, workflow_type=workflow, level=number, **_level_fields(spec))
    return group


def ensure_approval_groups(rows: list, fallback_role: str, report) -> None:
    with transaction.atomic():
        for row in rows:
            if ApprovalGroup.objects.filter(name=row['name']).exists():
                continue
            _create_group(row)
            report.add('approval groups')
        if fallback_role:
            settings_row = ApprovalRoutingSettings.objects.first() or ApprovalRoutingSettings()
            if settings_row.fallback_template_id is None:
                settings_row.fallback_template = _template(fallback_role)
                settings_row.save()
                report.notes.append(f'Approval fallback set to "{fallback_role}".')

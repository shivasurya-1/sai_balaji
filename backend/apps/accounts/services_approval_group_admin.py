"""
Settings > Approval rules > Groups: what the screen shows and how a change is saved (audit-logged, as the audit controls
standard requires for approval workflow rules). The views only check who is asking.
"""
from __future__ import annotations

from django.db import transaction

from apps.accounts.models import AuditLog, OrgUnit, PermissionTemplate, Position
from apps.accounts.models_approval_groups import WORKFLOW_CHOICES, ApprovalGroup, ApprovalGroupLevel, ApprovalRoutingSettings

WORKFLOW_LABELS = dict(WORKFLOW_CHOICES)


def level_label(level: ApprovalGroupLevel) -> str:
    """'Department head', 'Head Office HR (role, company-wide)', 'Executive Director (seat)', a person's name..."""
    kind = level.approver_kind
    if kind == ApprovalGroupLevel.KIND_PERSON:
        person = level.approver_user
        return (person.full_name or person.email) if person else 'A specific person (not chosen)'
    if kind == ApprovalGroupLevel.KIND_SEAT:
        return f'{level.approver_position.title} (seat)' if level.approver_position else 'A seat (not chosen)'
    if kind in (ApprovalGroupLevel.KIND_ROLE_ANY, ApprovalGroupLevel.KIND_ROLE_BRANCH):
        where = "in the employee's branch" if kind == ApprovalGroupLevel.KIND_ROLE_BRANCH else 'company-wide'
        return f'{level.approver_template.name} ({where})' if level.approver_template else 'A role (not chosen)'
    return level.get_approver_kind_display()


def serialize_level(level: ApprovalGroupLevel) -> dict:
    return {
        'level': level.level, 'approver_kind': level.approver_kind, 'label': level_label(level),
        'approver_user': str(level.approver_user_id) if level.approver_user_id else None,
        'approver_position': str(level.approver_position_id) if level.approver_position_id else None,
        'approver_template': str(level.approver_template_id) if level.approver_template_id else None,
        'is_inform_only': level.is_inform_only,
    }


def serialize_group(group: ApprovalGroup) -> dict:
    levels: dict = {}
    for level in group.levels.all().select_related('approver_user', 'approver_position', 'approver_template').order_by('workflow_type', 'level'):
        levels.setdefault(level.workflow_type, []).append(serialize_level(level))
    return {
        'id': str(group.pk), 'name': group.name, 'description': group.description, 'priority': group.priority,
        'is_active': group.is_active, 'branch_kind': group.branch_kind, 'chief_filter': group.chief_filter,
        'site_filter': group.site_filter,
        'branches': [str(pk) for pk in group.branches.values_list('pk', flat=True)],
        'role_templates': [str(pk) for pk in group.role_templates.values_list('pk', flat=True)],
        'org_units': [str(pk) for pk in group.org_units.values_list('pk', flat=True)],
        'sites': [str(pk) for pk in group.sites.values_list('pk', flat=True)],
        'levels': levels,
    }


def _audit(actor, action: str, group: ApprovalGroup, changes: dict, ip: str) -> None:
    AuditLog.objects.create(
        user=actor, action=action, module='settings', object_id=str(group.pk),
        changes={'group': group.name, **changes}, branch='', ip_address=ip,
    )


def save_group(serializer, actor, ip: str) -> ApprovalGroup:
    """Create or update a group from a valid ApprovalGroupSerializer; logs before/after."""
    before = serialize_group(serializer.instance) if serializer.instance is not None else None
    with transaction.atomic():
        group = serializer.save(updated_by=actor)
        after = serialize_group(group)
        after.pop('levels')
        if before is not None:
            before.pop('levels')
        _audit(actor, 'approval_group_saved', group, {'before': before, 'after': after}, ip)
    return group


def delete_group(group: ApprovalGroup, actor, ip: str) -> None:
    with transaction.atomic():
        _audit(actor, 'approval_group_deleted', group, {'before': serialize_group(group)}, ip)
        group.delete()


def save_levels(group: ApprovalGroup, workflow: str, levels: list, actor, ip: str) -> list:
    """Replace the group's levels for `workflow` with `levels` (validated rows). An empty list removes the workflow from
    the group, so the next matching group (or the company-wide rule) decides it instead."""
    with transaction.atomic():
        old = group.levels.filter(workflow_type=workflow)
        before = [serialize_level(level) for level in old.select_related('approver_user', 'approver_position', 'approver_template')]
        old.delete()
        created = [ApprovalGroupLevel.objects.create(group=group, workflow_type=workflow, **row) for row in levels]
        after = [serialize_level(level) for level in created]
        _audit(actor, 'approval_group_levels_saved', group, {'workflow': workflow, 'before': before, 'after': after}, ip)
    return after


def routing_settings() -> ApprovalRoutingSettings:
    return ApprovalRoutingSettings.objects.first() or ApprovalRoutingSettings.objects.create()


def save_fallback(template, actor, ip: str) -> ApprovalRoutingSettings:
    row = routing_settings()
    before = row.fallback_template.name if row.fallback_template else None
    row.fallback_template = template
    row.updated_by = actor
    row.save(update_fields=['fallback_template', 'updated_by', 'updated_at'])
    AuditLog.objects.create(
        user=actor, action='approval_fallback_saved', module='settings', object_id=str(row.pk),
        changes={'before': before, 'after': template.name if template else None}, branch='', ip_address=ip,
    )
    return row


def options() -> dict:
    """Everything the group editor offers in its dropdowns."""
    from apps.accounts.services_approver_assignment import rule_person_options
    from apps.branch.models import Branch
    from apps.hrms.models_project import Project

    seats = Position.objects.filter(is_active=True).select_related('org_unit').order_by('org_unit__name', 'title')
    return {
        'workflows': [{'value': value, 'label': label} for value, label in WORKFLOW_CHOICES],
        'approver_kinds': [{'value': value, 'label': label} for value, label in ApprovalGroupLevel.KIND_CHOICES],
        'branch_kinds': [{'value': value, 'label': label} for value, label in ApprovalGroup.BRANCH_KIND_CHOICES],
        'chief_filters': [{'value': value, 'label': label} for value, label in ApprovalGroup.CHIEF_CHOICES],
        'site_filters': [{'value': value, 'label': label} for value, label in ApprovalGroup.SITE_CHOICES],
        'branches': [{'value': str(b.pk), 'label': b.branch_name} for b in Branch.objects.order_by('branch_name')],
        'roles': [{'value': str(t.pk), 'label': t.name} for t in PermissionTemplate.objects.order_by('name')],
        'org_units': [{'value': str(u.pk), 'label': u.name} for u in OrgUnit.objects.filter(is_active=True).order_by('name')],
        'seats': [{'value': str(p.pk), 'label': f'{p.title} - {p.org_unit.name}'} for p in seats[:1000]],
        'sites': [{'value': str(p.pk), 'label': f'{p.code} {p.name}'} for p in Project.objects.exclude(status='completed').order_by('code')],
        'people': rule_person_options('leave'),
    }

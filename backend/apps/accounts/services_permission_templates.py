"""Role presets (PermissionTemplate) applied to seats and kept in step with them. See the model's docstring."""
from __future__ import annotations

import logging

from django.db import transaction

from apps.accounts.models import AuditLog, Permission, PermissionTemplate, Position, PositionPermission
from apps.accounts.services_sessions import current_holder_ids, force_relogin

logger = logging.getLogger(__name__)


def _write_seat(position: Position, template: PermissionTemplate, codenames: set, actor) -> bool:
    """Make one seat carry exactly the preset's permissions and flags and link it. True when anything changed."""
    have = set(position.position_permissions.values_list('permission__codename', flat=True))
    flags_differ = ((position.can_manage_team, position.can_manage_branch, position.data_scope)
                    != (template.can_manage_team, template.can_manage_branch, template.data_scope))
    changed = have != codenames or flags_differ
    position.position_permissions.exclude(permission__codename__in=codenames).delete()
    for permission in Permission.objects.filter(codename__in=codenames - have):
        PositionPermission.objects.create(position=position, permission=permission, granted_by=actor)
    position.can_manage_team = template.can_manage_team
    position.can_manage_branch = template.can_manage_branch
    position.data_scope = template.data_scope
    position.permission_template = template
    position.save(update_fields=['can_manage_team', 'can_manage_branch', 'data_scope', 'permission_template', 'updated_at'])
    return changed


def apply_template(template: PermissionTemplate, positions, actor) -> set:
    """Apply `template` to every seat in `positions` (replacing, not merging) and link them to it.
    Returns the ids of the people whose access changed; the caller logs them out."""
    codenames = set(template.permissions.values_list('codename', flat=True))
    affected: set = set()
    with transaction.atomic():
        for position in positions:
            if _write_seat(position, template, codenames, actor):
                affected |= set(current_holder_ids(position))
    return affected


def sync_linked_positions(template: PermissionTemplate, actor) -> int:
    """Re-apply an edited preset to every seat still linked to it. Returns how many seats were updated."""
    positions = list(template.linked_positions.all())
    affected = apply_template(template, positions, actor)
    if affected:
        force_relogin(affected)
    if positions:
        AuditLog.objects.create(
            user=actor, action='permission_template_synced', module='settings', object_id=str(template.pk),
            changes={'name': template.name, 'positions': [str(position.pk) for position in positions]},
        )
    logger.info('Preset %s re-applied to %s linked seat(s)', template.name, len(positions))
    return len(positions)

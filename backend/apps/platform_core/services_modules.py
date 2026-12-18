"""Modules Admin switches on and off in Settings > Modules (ModuleToggle), and what "off" means everywhere.

A switched-off module:
  - its API answers 403 (ModuleEnforcementMiddleware, the 403 design of services_module_enforcement);
  - its permissions count for nobody (core.permissions drops them), so menus, approvals, dashboards, reports and the
    permission editors that follow those permissions hide it, and its approvers are never asked;
  - its scheduled jobs and notifications do not fire (each job checks `is_on` first).

The toggle row with no legal entity is the installation's setting (one company per installation); a row for the primary
legal entity overrides it. No row = on. Initial values are data (migration 0025 switches off what Sai Balaji does not use).
Reads go straight to the database (one small query, only when a module's own permission or path is involved): a cached
value would survive a rolled-back change.
"""
from __future__ import annotations

import logging
import re

from apps.platform_core.models import LegalEntity, ModuleToggle

logger = logging.getLogger(__name__)

# The modules that can be switched off, with the permissions and API paths that belong to them.
MODULES = {
    'expenses': {
        'label': 'Expense claims',
        'permission_prefixes': ('expenses',),
        'paths': (r'^/api/expenses/', r'^/api/payroll/cycles/[^/]+/expense-summary/'),
    },
    'timesheets': {
        'label': 'Weekly timesheets',
        'permission_prefixes': ('timesheet',),
        'paths': (r'^/api/attendance/my-weekly-timesheet/', r'^/api/attendance/timesheets/', r'^/api/work-status/',
                  r'^/api/dashboard/employee/projects/'),
    },
    'referrals': {
        'label': 'Referrals',
        'permission_prefixes': ('referrals',),
        'paths': (r'^/api/recruitment/referral', r'^/api/payroll/cycles/[^/]+/referral-bonus-summary/'),
    },
}
_PATHS = {code: tuple(re.compile(pattern) for pattern in spec['paths']) for code, spec in MODULES.items()}


class UnknownModuleError(Exception):
    pass


def _primary_entity_id():
    return LegalEntity.objects.filter(is_primary=True).values_list('pk', flat=True).first()


def switched_off() -> frozenset[str]:
    """Codes of the modules that are off for this installation."""
    rows = list(ModuleToggle.objects.filter(module__in=MODULES).values_list('module', 'legal_entity_id', 'enabled'))
    if not rows:
        return frozenset()
    entity_id = _primary_entity_id() if any(entity for _, entity, _ in rows) else None
    state = {module: enabled for module, entity, enabled in rows if entity is None}
    state.update({module: enabled for module, entity, enabled in rows if entity is not None and entity == entity_id})
    return frozenset(module for module, enabled in state.items() if not enabled)


def is_on(code: str) -> bool:
    return code not in switched_off()


def module_of_permission(codename: str) -> str | None:
    prefix = (codename or '').split('.', 1)[0]
    return next((code for code, spec in MODULES.items() if prefix in spec['permission_prefixes']), None)


def module_of_path(path: str) -> str | None:
    return next((code for code, patterns in _PATHS.items() if any(p.match(path or '') for p in patterns)), None)


def drop_switched_off(codenames) -> list[str]:
    """`codenames` without the permissions of switched-off modules."""
    codenames = list(codenames)
    if not any(module_of_permission(codename) for codename in codenames):
        return codenames
    off = switched_off()
    return [codename for codename in codenames if module_of_permission(codename) not in off]


def module_states() -> list[dict]:
    off = switched_off()
    return [{'code': code, 'label': spec['label'], 'enabled': code not in off} for code, spec in MODULES.items()]


def set_module(code: str, enabled: bool, actor) -> dict:
    """Switch a module on or off for the whole installation, with an audit entry."""
    from apps.accounts.models import AuditLog

    if code not in MODULES:
        raise UnknownModuleError(code)
    before = is_on(code)
    toggle, _ = ModuleToggle.objects.get_or_create(module=code, legal_entity=None, defaults={'enabled': enabled})
    if toggle.enabled != enabled:
        toggle.enabled = enabled
        toggle.save(update_fields=['enabled', 'updated_at'])
    ModuleToggle.objects.filter(module=code, legal_entity__isnull=False).delete()   # one setting, not a hidden override
    AuditLog.objects.create(user=actor, action='module_toggle', module='settings', object_id=code,
                            changes={'module': code, 'enabled': {'from': before, 'to': enabled}})
    logger.info('Module %s switched %s by %s', code, 'on' if enabled else 'off', getattr(actor, 'pk', None))
    return {'code': code, 'label': MODULES[code]['label'], 'enabled': enabled}


def queryset_if_on(code: str, queryset):
    """`queryset`, or an empty one while module `code` is off (so dashboards stop counting its records)."""
    return queryset if is_on(code) else queryset.none()

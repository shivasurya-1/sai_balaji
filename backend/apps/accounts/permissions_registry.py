"""
Phase 4 Task A — permission registry. Scope cut, stated plainly: this
module does NOT attempt to hand-type a registry of the ~442 existing
`has_perm('...')` call-site codenames to diff against and mark
"removed" ones `is_deprecated` — building that list by hand risks
silently deprecating a permission a literal call site still checks,
which Rule 4 ("when in doubt, deny... never widen access silently")
makes the wrong kind of mistake to approximate. What IS built and real:

1. `generate_entity_permissions()` — Phase 2's own convention (every
   registered entity gets view/create/edit/delete/export/import
   codenames) implemented as a real, idempotent generator, synced via
   `sync_permissions`.
2. `tests_permission_registry.py` scans the actual source tree for every
   literal `has_perm('module.action')` / `has_perm("module.action")`
   call and asserts the codename exists in the database — a real,
   automated version of "every codename found in the 442 call sites
   must exist in the registry" that can never silently drift, because
   it re-scans the live source on every test run rather than trusting a
   hand-maintained list.
"""
from __future__ import annotations

ENTITY_PERMISSION_ACTIONS = ['view', 'create', 'edit', 'delete', 'export', 'import']


def generate_entity_permissions() -> dict:
    """Task A.1's "Phase 2 entities generate <entity>.view/create/edit/
    delete/export/import automatically" — for CORE entities only
    (custom-entity permissions are already created at publish time by
    services_custom_objects.publish_entity(), per Task A.1's own
    "keep it" instruction — not duplicated here)."""
    from apps.accounts.models import Permission
    from apps.platform_core.models import EntityDefinition

    created = unchanged = 0
    for entity in EntityDefinition.objects.filter(kind=EntityDefinition.KIND_CORE):
        for action in ENTITY_PERMISSION_ACTIONS:
            codename = f'{entity.code}.{action}'
            _, was_created = Permission.objects.get_or_create(
                codename=codename, defaults={'module': entity.code, 'action': action, 'description': f'{action.title()} {entity.plural_label or entity.label}'},
            )
            created += was_created
            unchanged += not was_created
    return {'created': created, 'unchanged': unchanged}


# Permissions defined in code (no migration needed): (codename, module, action, description, is_sensitive).
CODE_DEFINED_PERMISSIONS = [
    (
        'employees.view_workspace', 'employees', 'view_workspace',
        "Open an employee's workspace (attendance, leave, payslips, tax, requests...) read-only, exactly as they see it.",
        True,
    ),
    (
        'timesheet.approve', 'timesheet', 'approve',
        "Approve or send back weekly timesheets as the HR fallback approver, within your scope (the assigned manager does not need this).",
        False,
    ),
    (
        'timesheet.unlock', 'timesheet', 'unlock',
        'Reopen an approved weekly timesheet for correction, with a mandatory reason. The earlier version stays in its history.',
        True,
    ),
    (
        'timesheet.report', 'timesheet', 'report',
        'Run the timesheet reports (employee hours, project hours, billable hours, weekly summary) for your scope.',
        False,
    ),
    (
        'holidays.manage', 'holidays', 'manage',
        'Create, edit, delete and import holidays (Head Office HR). Everyone else can only view them.',
        False,
    ),
    (
        'comp_off.grant', 'comp_off', 'grant',
        'Grant comp off to an employee (for working on a weekly off or holiday), within your branch, region or company.',
        False,
    ),
    (
        'leave_rules.manage', 'leave_rules', 'manage',
        'Change the company leave and attendance rules: probation days, emergency leave cap, extra casual leave slabs, '
        'leave year, Sunday full-day window and biometric data retention (Head Office HR).',
        False,
    ),
    (
        'projects.view', 'projects', 'view',
        'See projects (sites), who works at each one and the headcount, within your branch or region.',
        False,
    ),
    (
        'projects.manage', 'projects', 'manage',
        'Add and edit projects, set their site geofence and Project Manager, and assign or move workers between sites.',
        False,
    ),
    (
        'documents.verify_branch', 'documents', 'verify_branch',
        "First level of employee document approval (Branch Admin), for employees in your branch.",
        False,
    ),
    (
        'documents.verify_admin', 'documents', 'verify_admin',
        'Second level of employee document approval (Admin), after the Branch Admin. SuperAdmin gives the final approval.',
        False,
    ),
    (
        'regions.manage', 'regions', 'manage',
        'Add and edit regions and choose which region each branch belongs to.',
        False,
    ),
    (
        'employees.transfer_branch', 'employees', 'transfer_branch',
        "Move an employee to another master branch from an effective date, with an optional new seat and salary "
        "(Head Office HR). Payroll pays a whole period from the branch held on its last day.",
        True,
    ),
    (
        'performance.admin', 'performance', 'admin',
        'Run performance and probation reviews: start or close a review, choose whose input to ask, what each person may see '
        'and by when, read every input, and make the final decision (Admin / SuperAdmin only).',
        True,
    ),
]


def sync_code_defined_permissions() -> dict:
    from apps.accounts.models import Permission

    created = unchanged = 0
    for codename, module, action, description, is_sensitive in CODE_DEFINED_PERMISSIONS:
        _, was_created = Permission.objects.get_or_create(
            codename=codename,
            defaults={'module': module, 'action': action, 'description': description, 'is_sensitive': is_sensitive},
        )
        created += was_created
        unchanged += not was_created
    return {'created': created, 'unchanged': unchanged}


# Sai Balaji role presets every installation starts with (Settings > Access > Permission templates). SuperAdmin is the
# superuser account itself, not a preset. Applying a preset links the seat to it, so SuperAdmin edits a role in one place
# (services_permission_templates). Every employee also gets the company baseline (punch, apply leave, own data).
# 'data_scope' sets how much of the company the seat sees (core.access): Management and Head Office HR see every branch,
# the Regional Admin every branch in their region, a Branch Admin their branch, a Project Manager their team.
DEFAULT_PERMISSION_TEMPLATES = [
    {
        'name': 'Admin',
        'description': 'Manages HR, branches and regions; approves promotions and documents with SuperAdmin; grants comp off. Cannot hand out settings.edit.',
        'can_manage_team': False, 'can_manage_branch': False, 'data_scope': 'company',
        'permissions': [
            'settings.edit', 'settings.view', 'leave_rules.manage', 'comp_off.grant', 'leave.record', 'branches.view', 'branches.create', 'branches.edit', 'regions.manage',
            'employees.view', 'employees.create', 'employees.edit', 'employees.export', 'employees.approve', 'employees.confirm',
            'employees.view_sensitive', 'documents.view', 'documents.edit', 'org_chart.view', 'org_structure.create',
            'org_structure.edit', 'audit.view', 'dashboard.view_company_wide', 'reports.view', 'reports.export',
            'payroll.view', 'payroll.create', 'payroll.edit', 'payroll.export', 'leave.view', 'leave.approve',
            'attendance.view', 'attendance.export', 'projects.view', 'projects.manage', 'announcements.view',
            'announcements.create', 'announcements.edit', 'documents.verify_admin', 'performance.admin',
            # Raises the pay change / promotion Admin decides in a review; a second person approves it on its route.
            'employees.raise_action',
        ],
    },
    {
        'name': 'Management',
        'description': 'Views company-wide dashboards and reports. No day-to-day data entry.',
        'can_manage_team': False, 'can_manage_branch': False, 'data_scope': 'company',
        'permissions': [
            'dashboard.view_company_wide', 'reports.view', 'reports.export', 'employees.view', 'attendance.view',
            'leave.view', 'projects.view', 'branches.view', 'org_chart.view',
        ],
    },
    {
        'name': 'Head Office HR',
        'description': 'Second-level leave approval, attendance regularization, expenses, payroll, promotions, holidays and the team calendar.',
        'can_manage_team': False, 'can_manage_branch': False, 'data_scope': 'company',
        'permissions': [
            'holidays.manage', 'leave_rules.manage', 'comp_off.grant', 'leave.view', 'leave.approve', 'leave.record', 'attendance.view', 'attendance.create', 'attendance.edit',
            'attendance.export', 'expenses.view', 'expenses.approve', 'payroll.view', 'payroll.create', 'payroll.edit',
            'payroll.export', 'employees.view', 'employees.create', 'employees.edit', 'employees.export',
            'employees.view_sensitive', 'documents.view', 'documents.edit', 'onboarding.approve', 'onboarding.edit',
            'separation.approve', 'tax_declarations.approve', 'hr_help.respond', 'wfh.approve', 'timesheet.approve',
            'employees.raise_action', 'employees.transfer_branch',
            # Head Office HR runs the structure centrally: org chart, seats and placements, branches, project workforce.
            'org_chart.view', 'org_structure.create', 'org_structure.edit', 'branches.view', 'projects.manage',
            'projects.view', 'reports.view', 'reports.export', 'dashboard.view_company_wide', 'announcements.view',
            'announcements.create', 'announcements.edit', 'audit.view',
        ],
    },
    {
        'name': 'Regional Admin',
        'description': 'View only: branch data and reports for the branches in the region. No payroll, approvals or edits.',
        'can_manage_team': False, 'can_manage_branch': False, 'data_scope': 'region',
        'permissions': [
            'branches.view', 'employees.view', 'attendance.view', 'leave.view', 'projects.view', 'reports.view', 'org_chart.view',
        ],
    },
    {
        'name': 'Branch Admin',
        'description': 'Leave management for the branch and first-level document approval. No payroll; holidays are view only.',
        'can_manage_team': False, 'can_manage_branch': True, 'data_scope': 'branch',
        'permissions': [
            'leave.view', 'leave.approve', 'employees.view', 'attendance.view', 'attendance.create', 'documents.view',
            'documents.edit', 'documents.verify_branch', 'projects.view', 'projects.manage', 'wfh.approve', 'announcements.view',
        ],
    },
    {
        'name': 'Project Manager',
        'description': 'First-level leave approval for the team and the team calendar. No payroll or holidays.',
        'can_manage_team': True, 'can_manage_branch': False, 'data_scope': 'default',
        'permissions': ['leave.view', 'leave.approve', 'attendance.view', 'attendance.create', 'employees.view', 'projects.view'],
    },
    {
        'name': 'Employee',
        'description': 'Punch in, apply for leave, request a payslip and see their own data (the company baseline). No team calendar.',
        'can_manage_team': False, 'can_manage_branch': False, 'data_scope': 'default',
        'permissions': [],
    },
]


def sync_default_permission_templates() -> dict:
    """Create the default templates that are missing. An existing template (same name) is NEVER changed, so an admin's edits
    survive every migrate; a default that was deleted comes back, the same as a code-defined permission would."""
    import logging

    from apps.accounts.models import Permission, PermissionTemplate

    created = unchanged = 0
    for spec in DEFAULT_PERMISSION_TEMPLATES:
        template, was_created = PermissionTemplate.objects.get_or_create(
            name=spec['name'],
            defaults={'description': spec['description'], 'can_manage_team': spec['can_manage_team'],
                      'can_manage_branch': spec['can_manage_branch'], 'data_scope': spec.get('data_scope', 'default')},
        )
        if not was_created:
            # data_scope arrived after these presets: fill it in once, while it is still the field default.
            if template.data_scope == 'default' and spec.get('data_scope', 'default') != 'default':
                template.data_scope = spec['data_scope']
                template.save(update_fields=['data_scope', 'updated_at'])
            unchanged += 1
            continue
        found = list(Permission.objects.filter(codename__in=spec['permissions']))
        template.permissions.set(found)
        missing = set(spec['permissions']) - {permission.codename for permission in found}
        if missing:
            logging.getLogger(__name__).warning('Default template %r is missing permission(s): %s', spec['name'], ', '.join(sorted(missing)))
        created += 1
    return {'created': created, 'unchanged': unchanged}


def sync() -> dict:
    entity = generate_entity_permissions()
    code = sync_code_defined_permissions()
    return {'created': entity['created'] + code['created'], 'unchanged': entity['unchanged'] + code['unchanged']}

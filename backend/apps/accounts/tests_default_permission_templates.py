"""The Sai Balaji role presets: what each one holds and does not hold, and how they are synced (no database needed)."""
from unittest import mock

from django.test import SimpleTestCase

from apps.accounts.models import Permission, PermissionTemplate
from apps.accounts.permissions_registry import DEFAULT_PERMISSION_TEMPLATES, sync_default_permission_templates

PRESETS = {spec['name']: spec for spec in DEFAULT_PERMISSION_TEMPLATES}
EXPECTED_NAMES = ['Admin', 'Branch Admin', 'Employee', 'Head Office HR', 'Management', 'Project Manager', 'Regional Admin']
PAYROLL = {'payroll.view', 'payroll.create', 'payroll.edit', 'payroll.delete', 'payroll.export'}
EDITS = {
    'employees.create', 'employees.edit', 'employees.delete', 'attendance.create', 'attendance.edit', 'attendance.delete',
    'leave.approve', 'expenses.approve', 'documents.edit', 'projects.manage', 'branches.edit', 'holidays.manage',
}


def codenames(name: str) -> set:
    return set(PRESETS[name]['permissions'])


class PresetDefinitionTests(SimpleTestCase):
    def test_all_presets_exist_once(self):
        self.assertEqual(sorted(PRESETS), EXPECTED_NAMES)
        self.assertEqual(len(DEFAULT_PERMISSION_TEMPLATES), len(PRESETS))

    def test_every_codename_is_module_dot_action_and_listed_once(self):
        for spec in DEFAULT_PERMISSION_TEMPLATES:
            self.assertEqual(len(spec['permissions']), len(set(spec['permissions'])), spec['name'])
            for codename in spec['permissions']:
                self.assertRegex(codename, r'^[a-z_]+\.[a-z_]+$')

    def test_payroll_only_for_head_office_hr_and_admin(self):
        for name in PRESETS:
            has_payroll = bool(codenames(name) & PAYROLL)
            self.assertEqual(has_payroll, name in {'Admin', 'Head Office HR'}, name)

    def test_only_head_office_hr_edits_holidays(self):
        for name in PRESETS:
            self.assertEqual('holidays.manage' in codenames(name), name == 'Head Office HR', name)

    def test_only_admin_holds_settings_edit(self):
        for name in PRESETS:
            self.assertEqual('settings.edit' in codenames(name), name == 'Admin', name)

    def test_view_only_roles_change_nothing(self):
        for name in ('Management', 'Regional Admin', 'Employee'):
            self.assertEqual(codenames(name) & EDITS, set(), name)

    def test_leave_approval_levels(self):
        self.assertIn('leave.approve', codenames('Project Manager'))
        self.assertIn('leave.approve', codenames('Head Office HR'))
        self.assertIn('leave.approve', codenames('Branch Admin'))

    def test_head_office_hr_controls_the_structure(self):
        # Migration 0239 adds the same rights to an existing installation's preset.
        structure = {'org_chart.view', 'org_structure.create', 'org_structure.edit', 'branches.view', 'projects.manage'}
        self.assertLessEqual(structure, codenames('Head Office HR'))

    def test_scope_flags(self):
        self.assertTrue(PRESETS['Project Manager']['can_manage_team'])
        self.assertTrue(PRESETS['Branch Admin']['can_manage_branch'])
        others = set(PRESETS) - {'Project Manager', 'Branch Admin'}
        for name in others:
            self.assertFalse(PRESETS[name]['can_manage_team'] or PRESETS[name]['can_manage_branch'], name)


class SyncTests(SimpleTestCase):
    def run_sync(self, existing: bool):
        template = mock.MagicMock()
        with mock.patch.object(PermissionTemplate, 'objects') as templates, mock.patch.object(Permission, 'objects') as perms:
            templates.get_or_create.return_value = (template, not existing)
            perms.filter.side_effect = lambda codename__in: [mock.MagicMock(codename=codename) for codename in codename__in]
            result = sync_default_permission_templates()
        return result, template, templates

    def test_a_missing_preset_is_created_with_its_permissions_and_flags(self):
        result, template, templates = self.run_sync(existing=False)
        self.assertEqual(result, {'created': len(PRESETS), 'unchanged': 0})
        self.assertEqual(template.permissions.set.call_count, len(PRESETS))
        defaults = {call.kwargs['name']: call.kwargs['defaults'] for call in templates.get_or_create.call_args_list}
        self.assertTrue(defaults['Branch Admin']['can_manage_branch'])
        self.assertTrue(defaults['Project Manager']['can_manage_team'])

    def test_an_existing_preset_is_never_changed(self):
        result, template, _templates = self.run_sync(existing=True)
        self.assertEqual(result, {'created': 0, 'unchanged': len(PRESETS)})
        template.permissions.set.assert_not_called()

    def test_a_codename_that_does_not_exist_yet_is_reported_not_fatal(self):
        template = mock.MagicMock()
        with mock.patch.object(PermissionTemplate, 'objects') as templates, mock.patch.object(Permission, 'objects') as perms, \
                self.assertLogs('apps.accounts.permissions_registry', level='WARNING') as logs:
            templates.get_or_create.return_value = (template, True)
            perms.filter.return_value = [mock.MagicMock(codename='leave.approve')]
            result = sync_default_permission_templates()
        self.assertEqual(result['created'], len(PRESETS))
        self.assertIn('missing permission', logs.output[0])

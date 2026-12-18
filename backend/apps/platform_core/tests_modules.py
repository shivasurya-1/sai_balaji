"""Settings > Modules (Sai Balaji, 17 Dec 2026): Expense claims, Weekly timesheets and Referrals switched off by data; a
switched-off module's API answers 403, its permissions count for nobody (so menus and approvals hide it) and its jobs skip."""
from __future__ import annotations

from importlib import import_module

from django.apps import apps as django_apps
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog
from apps.platform_core.models import ModuleToggle
from apps.platform_core.services_modules import is_on, module_of_path, set_module, switched_off
from core.permissions import effective_permission_codenames, has_perm


class ModuleSwitchTests(TestCase):
    def setUp(self):
        self.admin = make_user('mod-admin@test.com', employee_id='MOD000', is_superuser=True)
        self.employee = make_user('mod-emp@test.com', employee_id='MOD001',
                                  role=make_role('mod_emp', permission_codenames=['expenses.view', 'expenses.approve', 'leave.view']))
        self.client = APIClient()

    def test_everything_is_on_until_switched_off(self):
        self.assertEqual(switched_off(), frozenset())
        self.assertTrue(has_perm(self.employee, 'expenses.view'))

    def test_switched_off_module_endpoints_refuse_with_403(self):
        set_module('expenses', False, self.admin)
        self.client.force_authenticate(self.employee)
        response = self.client.get('/api/expenses/')
        self.assertEqual(response.status_code, 403)
        self.assertFalse(response.json()['success'])
        self.assertNotEqual(self.client.get('/api/recruitment/referrals/').status_code, 403)   # referrals still on

    def test_switched_off_module_permissions_drop_out_of_the_menu_payload(self):
        set_module('expenses', False, self.admin)
        codenames = effective_permission_codenames(self.employee)
        self.assertNotIn('expenses.view', codenames)
        self.assertNotIn('expenses.approve', codenames)
        self.assertIn('leave.view', codenames)
        self.assertNotIn('expenses.approve', effective_permission_codenames(self.admin))
        self.assertFalse(has_perm(self.admin, 'expenses.approve'))

    def test_switching_back_on_restores_it(self):
        set_module('referrals', False, self.admin)
        set_module('referrals', True, self.admin)
        self.assertTrue(is_on('referrals'))
        self.assertEqual(AuditLog.objects.filter(action='module_toggle', object_id='referrals').count(), 2)

    def test_module_paths(self):
        self.assertEqual(module_of_path('/api/expenses/12/'), 'expenses')
        self.assertEqual(module_of_path('/api/attendance/timesheets/team/'), 'timesheets')
        self.assertEqual(module_of_path('/api/recruitment/referral-bonuses/'), 'referrals')
        self.assertIsNone(module_of_path('/api/recruitment/candidates/'))
        self.assertIsNone(module_of_path('/api/projects/'))   # Transfers and projects are never switched off here

    def test_api_lists_and_switches_for_admin_only(self):
        self.client.force_authenticate(self.employee)
        listed = self.client.get(reverse('platform-module-list')).json()['data']
        self.assertEqual({row['code'] for row in listed['modules']}, {'expenses', 'timesheets', 'referrals'})
        self.assertFalse(listed['can_edit'])
        url = reverse('platform-module-switch', args=['timesheets'])
        self.assertEqual(self.client.patch(url, {'enabled': False}, format='json').status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.patch(url, {'enabled': False}, format='json').status_code, 200)
        self.assertFalse(is_on('timesheets'))
        self.assertEqual(self.client.patch(reverse('platform-module-switch', args=['nope']), {'enabled': False}, format='json').status_code, 404)

    def test_scheduled_jobs_skip_switched_off_modules(self):
        from apps.attendance.tasks import send_timesheet_approver_reminders, send_timesheet_employee_reminders
        set_module('timesheets', False, self.admin)
        self.assertEqual(send_timesheet_employee_reminders(), {'skipped': 'timesheets switched off'})
        self.assertEqual(send_timesheet_approver_reminders(), {'skipped': 'timesheets switched off'})


class InstallationDataTests(TestCase):
    def test_migration_switches_off_the_three_unused_modules_and_keeps_a_saved_choice(self):
        migration = import_module('apps.platform_core.migrations.0025_switch_off_unused_modules')
        ModuleToggle.objects.all().delete()
        ModuleToggle.objects.create(module='referrals', legal_entity=None, enabled=True)   # someone already switched it on
        migration.switch_off(django_apps, None)
        self.assertEqual(switched_off(), frozenset({'expenses', 'timesheets'}))

"""Writes to views that keep no audit rows of their own are recorded by core.audit_middleware (field names only)."""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog


class WriteAuditMiddlewareTests(TestCase):
    def setUp(self):
        self.hr = make_user('auditmw@example.com', employee_id='AMW1',
                            role=make_role('auditmw_hr', permission_codenames=['leave_rules.manage']))
        self.client = APIClient()
        self.client.force_authenticate(self.hr)

    def test_successful_policy_change_is_recorded_without_values(self):
        self.client.get('/api/leave/policy/')   # creates the default policies
        response = self.client.put('/api/leave/policy/sick/', {'maximum_consecutive_days': 4}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        row = AuditLog.objects.get(user=self.hr, module='leave')
        self.assertEqual((row.action, row.object_id), ('put:LeavePolicyView', 'sick'))
        self.assertEqual(row.changes['fields'], ['maximum_consecutive_days'])
        self.assertNotIn('4', str(row.changes['fields']))

    def test_refused_write_and_leave_approvers_are_not_recorded(self):
        approver = make_user('auditmw2@example.com', employee_id='AMW2',
                             role=make_role('auditmw_pm', permission_codenames=['leave.approve']))
        client = APIClient()
        client.force_authenticate(approver)
        self.assertEqual(client.put('/api/leave/policy/casual/', {'maximum_consecutive_days': 9}, format='json').status_code, 403)
        self.assertFalse(AuditLog.objects.filter(module='leave').exists())

"""Settings > Approval rules > Groups API: settings.edit only, validated levels, audit-logged, preview."""
from __future__ import annotations

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import ApprovalGroup, AuditLog, PermissionTemplate


class ApprovalGroupApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = make_user('ag.admin@example.com', employee_id='AGA001', role=make_role('ag_admin', permission_codenames=['settings.edit']))
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)
        self.role = PermissionTemplate.objects.get_or_create(name='Test HR Role')[0]

    def _create(self, **extra):
        body = {'name': 'Head Office staff', 'priority': 10, 'branch_kind': 'head_office', **extra}
        return self.client.post(reverse('approval-group-list'), body, format='json')

    def test_only_settings_editors_may_use_it(self):
        clerk = make_user('ag.clerk@example.com', employee_id='AGA002')
        other = APIClient()
        other.force_authenticate(user=clerk)
        self.assertEqual(other.get(reverse('approval-group-list')).status_code, 403)
        self.assertEqual(other.get(reverse('approval-routing-settings')).status_code, 403)

    def test_create_list_edit_and_delete_a_group_with_audit(self):
        created = self._create()
        self.assertEqual(created.status_code, 201, created.json())
        group_id = created.json()['data']['id']
        listing = self.client.get(reverse('approval-group-list')).json()['data']
        self.assertEqual((listing['count'], listing['results'][0]['name']), (1, 'Head Office staff'))
        patched = self.client.patch(reverse('approval-group-detail', args=[group_id]), {'priority': 5}, format='json')
        self.assertEqual(patched.json()['data']['priority'], 5)
        self.assertTrue(AuditLog.objects.filter(action='approval_group_saved', object_id=group_id).exists())
        self.assertEqual(self.client.delete(reverse('approval-group-detail', args=[group_id])).status_code, 200)
        self.assertFalse(ApprovalGroup.objects.exists())
        self.assertTrue(AuditLog.objects.filter(action='approval_group_deleted', object_id=group_id).exists())

    def test_duplicate_names_and_empty_site_lists_are_refused(self):
        self._create()
        self.assertEqual(self._create().status_code, 400)
        self.assertEqual(self._create(name='Sites', site_filter='listed_sites').status_code, 400)

    def test_levels_are_validated_and_saved(self):
        group_id = self._create().json()['data']['id']
        url = reverse('approval-group-levels', args=[group_id])

        def put(levels):
            return self.client.put(url, {'workflow_type': 'leave', 'levels': levels}, format='json')

        role_level = {'level': 1, 'approver_kind': 'role_any', 'approver_template': str(self.role.pk)}
        self.assertEqual(put([{'level': 1, 'approver_kind': 'role_any'}]).status_code, 400)               # role missing
        self.assertEqual(put([{**role_level, 'is_inform_only': True}]).status_code, 400)                  # nobody decides
        three = [role_level, {'level': 2, 'approver_kind': 'department_head'}, {'level': 3, 'approver_kind': 'hr'}]
        self.assertEqual(put(three).status_code, 400)                                                     # three approvers
        ok = put([role_level, {'level': 2, 'approver_kind': 'department_head', 'is_inform_only': True}])
        self.assertEqual(ok.status_code, 200, ok.json())
        levels = self.client.get(reverse('approval-group-detail', args=[group_id])).json()['data']['levels']['leave']
        self.assertEqual([(row['approver_kind'], row['is_inform_only']) for row in levels], [('role_any', False), ('department_head', True)])
        self.assertEqual(levels[0]['label'], 'Test HR Role (company-wide)')
        self.assertTrue(AuditLog.objects.filter(action='approval_group_levels_saved', object_id=group_id).exists())
        self.assertEqual(put([]).status_code, 200)                                                       # removes the workflow

    def test_fallback_role_and_options(self):
        response = self.client.patch(reverse('approval-routing-settings'), {'fallback_template': str(self.role.pk)}, format='json')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['fallback_template'], str(self.role.pk))
        self.assertIn('role_branch', [kind['value'] for kind in data['options']['approver_kinds']])

    def test_preview_shows_the_route_without_raising_anything(self):
        employee = make_user('ag.emp@example.com', employee_id='AGA003')
        response = self.client.get(reverse('approval-route-preview'), {'employee': str(employee.pk), 'workflow': 'leave'})
        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()['data']['group'], '')
        self.assertEqual(self.client.get(reverse('approval-route-preview'), {'employee': 'nope'}).status_code, 404)

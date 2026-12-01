"""settings.edit (managing access) is the superuser's (SuperAdmin's) decision alone, on every access screen."""
from __future__ import annotations

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import Position
from apps.accounts.services_access_guards import grant_refusal


class GrantRefusalUnitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user(
            'gr_admin@test.com', employee_id='GR001',
            role=make_role('gr_admin', permission_codenames=['settings.edit', 'settings.view', 'leave.approve']),
        )
        cls.superuser = make_user('gr_super@test.com', employee_id='GR002', is_superuser=True)

    def test_superuser_may_change_anything(self):
        self.assertIsNone(grant_refusal(self.superuser, [], ['settings.edit', 'payroll.edit']))

    def test_admin_may_not_grant_or_remove_settings_edit(self):
        self.assertIsNotNone(grant_refusal(self.admin, [], ['settings.edit']))
        self.assertIsNotNone(grant_refusal(self.admin, ['settings.edit'], []))

    def test_admin_may_still_change_other_permissions(self):
        self.assertIsNone(grant_refusal(self.admin, [], ['leave.approve']))
        self.assertIsNone(grant_refusal(self.admin, ['payroll.edit'], ['leave.view']))
        self.assertIsNone(grant_refusal(self.admin, ['settings.edit', 'leave.view'], ['settings.edit']))


class SeatPermissionEndpointTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user(
            'gr_seat_admin@test.com', employee_id='GR010',
            role=make_role('gr_seat_admin', permission_codenames=['settings.edit', 'org_chart.view', 'leave.approve']),
        )
        cls.other = make_user('gr_seat_other@test.com', employee_id='GR011', role=make_role('gr_seat_other', permission_codenames=['leave.view']))
        cls.position = Position.objects.exclude(placements__employee=cls.admin).filter(placements__employee=cls.other).first()

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def _put(self, codenames):
        return self.client.put(f'/api/org-structure/positions/{self.position.pk}/permissions/', {'codenames': codenames}, format='json')

    def test_cannot_make_another_seat_full_access(self):
        self.assertEqual(self._put(['leave.view', 'settings.edit']).status_code, 403)

    def test_can_change_other_permissions(self):
        self.assertEqual(self._put(['leave.view', 'leave.approve']).status_code, 200)

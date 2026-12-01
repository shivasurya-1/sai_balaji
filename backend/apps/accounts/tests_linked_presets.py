"""Role presets stay linked to the seats they were applied to: editing the preset updates them; editing a seat by hand unlinks it."""
from __future__ import annotations

from datetime import date, timedelta

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.factories import make_permission, make_user
from apps.accounts.models import OrgUnit, PermissionTemplate, Placement, Position


def _codes(position: Position) -> set:
    return set(position.position_permissions.values_list('permission__codename', flat=True))


class LinkedPresetTests(TestCase):
    def setUp(self):
        cache.clear()
        self.superuser = make_user('preset_super@test.com', employee_id='PST000', is_superuser=True)
        self.client = APIClient()
        self.client.force_authenticate(self.superuser)
        for codename in ('leave.view', 'leave.approve', 'attendance.view'):
            make_permission(codename)
        unit = OrgUnit.objects.create(name='Preset Unit')
        self.seat = Position.objects.create(org_unit=unit, title='Site Lead', grade='L2')
        self.holder = make_user('preset_holder@test.com', employee_id='PST001')
        Placement.objects.create(position=self.seat, employee=self.holder, effective_from=date.today() - timedelta(days=1))
        self.preset = PermissionTemplate.objects.create(name='Test Site Lead', can_manage_team=True)
        self.preset.permissions.set([make_permission('leave.view')])

    def _apply(self):
        response = self.client.post(f'/api/settings/permission-templates/{self.preset.pk}/apply/', {'position_ids': [str(self.seat.pk)]}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.seat.refresh_from_db()

    def _edit_preset(self, codenames):
        response = self.client.put(
            f'/api/settings/permission-templates/{self.preset.pk}/',
            {'name': self.preset.name, 'description': '', 'can_manage_team': True, 'can_manage_branch': False, 'codenames': codenames},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.seat.refresh_from_db()

    def test_applying_links_the_seat(self):
        self._apply()
        self.assertEqual(self.seat.permission_template_id, self.preset.pk)
        self.assertEqual(_codes(self.seat), {'leave.view'})
        self.assertTrue(self.seat.can_manage_team)

    def test_editing_the_preset_updates_linked_seats_and_logs_holders_out(self):
        self._apply()
        token = RefreshToken.for_user(self.holder)
        self._edit_preset(['leave.view', 'leave.approve'])
        self.assertEqual(_codes(self.seat), {'leave.view', 'leave.approve'})
        self.assertTrue(BlacklistedToken.objects.filter(token__jti=str(token['jti'])).exists())

    def test_editing_the_seat_by_hand_unlinks_it(self):
        self._apply()
        response = self.client.put(f'/api/org-structure/positions/{self.seat.pk}/permissions/', {'codenames': ['attendance.view']}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.seat.refresh_from_db()
        self.assertIsNone(self.seat.permission_template_id)
        self._edit_preset(['leave.view', 'leave.approve'])
        self.assertEqual(_codes(self.seat), {'attendance.view'})

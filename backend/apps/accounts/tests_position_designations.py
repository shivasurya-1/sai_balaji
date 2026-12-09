"""
Designations are connected to the org chart (QA round 1, 5a).

A position (seat) picks a Designation from the master list; whoever holds the seat gets that designation as their
designation text, which payslips, reports and leave/salary rules read. Renaming a designation reaches the holders, and a
deactivated designation cannot be newly given to a seat.
"""
from __future__ import annotations

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import OrgUnit, Position, User
from apps.accounts.models_org_masters import Designation
from apps.accounts.services_placement import assign_position, position_designation


class PositionDesignationTests(TestCase):
    def setUp(self):
        cache.clear()
        role = make_role('desig_admin', permission_codenames=['org_structure.edit', 'org_chart.view', 'settings.edit'])
        self.admin = make_user('desig_admin@test.com', role=role, employee_id='DG001')
        self.client = APIClient()
        self.client.force_authenticate(user=self.admin)
        self.unit = OrgUnit.objects.create(name='Designation Test Unit')
        self.engineer = Designation.objects.create(code='SR_ENGINEER', name='Senior Engineer')
        self.position = Position.objects.create(org_unit=self.unit, title='Backend seat', grade='L3')
        self.holder = make_user('desig_holder@test.com', employee_id='DG010')
        assign_position(self.holder, self.position, effective_from=timezone.localdate())

    def _set_designation(self, designation_id):
        return self.client.put(
            f'/api/org-structure/positions/{self.position.pk}/', {'designation_ref': designation_id}, format='json',
        )

    def test_seat_without_designation_falls_back_to_title(self):
        self.assertEqual(position_designation(self.position), 'Backend seat')
        self.holder.refresh_from_db()
        self.assertEqual(self.holder.designation, 'Backend seat')

    def test_choosing_a_designation_sets_the_holders_designation(self):
        response = self._set_designation(str(self.engineer.pk))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['data']['designation_name'], 'Senior Engineer')
        self.holder.refresh_from_db()
        self.assertEqual(self.holder.designation, 'Senior Engineer')

    def test_deactivated_designation_cannot_be_newly_chosen(self):
        retired = Designation.objects.create(code='OLD', name='Old Title', is_active=False)
        response = self._set_designation(str(retired.pk))
        self.assertEqual(response.status_code, 400)
        self.assertIn('deactivated', response.json()['message'])

    def test_seat_keeps_a_designation_deactivated_later(self):
        self._set_designation(str(self.engineer.pk))
        self.engineer.is_active = False
        self.engineer.save()
        response = self.client.put(
            f'/api/org-structure/positions/{self.position.pk}/',
            {'designation_ref': str(self.engineer.pk), 'grade': 'L4'}, format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)

    def test_renaming_a_designation_reaches_the_holder(self):
        self._set_designation(str(self.engineer.pk))
        response = self.client.put(
            f'/api/org-structure/designations/{self.engineer.pk}/', {'name': 'Lead Engineer'}, format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.holder.refresh_from_db()
        self.assertEqual(self.holder.designation, 'Lead Engineer')

    def test_rename_keeps_a_hand_corrected_designation(self):
        self._set_designation(str(self.engineer.pk))
        User.objects.filter(pk=self.holder.pk).update(designation='Custom', designation_synced_from_position=False)
        self.client.put(f'/api/org-structure/designations/{self.engineer.pk}/', {'name': 'Lead Engineer'}, format='json')
        self.holder.refresh_from_db()
        self.assertEqual(self.holder.designation, 'Custom')

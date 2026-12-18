"""Extra punch locations (Sai Balaji, 17 Dec 2026): a device punch counts at the master branch, the current site or any
extra branch/site listed on the employee's record; anywhere else it is rejected as before."""
from __future__ import annotations

from datetime import date, datetime, timezone as dt_timezone

from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import AuditLog
from apps.attendance.models_device import AttendanceDevice
from apps.attendance.services_device_locations import devices_for_employee
from apps.attendance.services_device_push import push_punches
from apps.attendance.tests_devices import _SiteFixture
from apps.hrms.models_project import Project
from apps.hrms.services_punch_locations import PunchLocationError, set_locations


class PunchLocationPushTests(_SiteFixture):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.vizag_device = AttendanceDevice.objects.create(code='VZG-THUMB', name='Vizag thumb', branch=cls.other_branch)
        cls.other_site = Project.objects.create(code='SITE-2', name='Site Two', branch=cls.other_branch, start_date=date(2026, 1, 1))
        cls.other_site_device = AttendanceDevice.objects.create(
            code='SITE2-THUMB', name='Site 2 thumb', branch=cls.other_branch, project=cls.other_site)

    def _push(self, device, code, punch_id):
        return push_punches(device, [{
            'device_punch_id': punch_id, 'employee_code': code, 'punch_type': 'IN',
            'device_time': datetime(2026, 3, 2, 3, 30, tzinfo=dt_timezone.utc),
        }])[0]

    def _log(self, device, punch_id):
        return device.punch_logs.get(device_punch_id=punch_id)

    def test_unlisted_branch_device_still_rejects(self):
        self.assertEqual(self._push(self.vizag_device, 'DEV002', 'L1').status, 'rejected')
        self.assertEqual(self._log(self.vizag_device, 'L1').reject_reason, 'wrong_branch')

    def test_listed_branch_device_accepts_and_records_the_location(self):
        set_locations(self.office, [self.other_branch.pk], [], self.admin)
        self.assertEqual(self._push(self.vizag_device, 'DEV002', 'L2').status, 'accepted')
        log = self._log(self.vizag_device, 'L2')
        self.assertEqual(log.location_match, 'punch_location')
        self.assertEqual(log.punch.branch_id, self.other_branch.pk)

    def test_listed_site_device_accepts_someone_not_assigned_there(self):
        self.assertEqual(self._push(self.other_site_device, 'DEV002', 'L3').status, 'rejected')
        set_locations(self.office, [], [self.other_site.pk], self.admin)
        self.assertEqual(self._push(self.other_site_device, 'DEV002', 'L4').status, 'accepted')

    def test_listing_a_branch_does_not_open_its_site_devices(self):
        set_locations(self.office, [self.other_branch.pk], [], self.admin)
        self.assertEqual(self._push(self.other_site_device, 'DEV002', 'L5').status, 'rejected')

    def test_master_branch_and_current_site_are_recorded(self):
        self._push(self.office_device, 'DEV002', 'L6')
        self._push(self.site_device, 'DEV001', 'L7')
        self.assertEqual(self._log(self.office_device, 'L6').location_match, 'master_branch')
        self.assertEqual(self._log(self.site_device, 'L7').location_match, 'site_assignment')

    def test_devices_for_employee_lists_every_device_that_takes_their_punches(self):
        set_locations(self.office, [self.other_branch.pk], [self.other_site.pk], self.admin)
        found = {device.code: match for device, match in devices_for_employee(self.office, date(2026, 3, 2))}
        self.assertEqual(found, {'HYD-THUMB': 'master_branch', 'VZG-THUMB': 'punch_location', 'SITE2-THUMB': 'punch_location'})

    def test_master_branch_cannot_be_listed_again(self):
        with self.assertRaises(PunchLocationError):
            set_locations(self.office, [self.branch.pk], [], self.admin)


class PunchLocationApiTests(_SiteFixture):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.url = reverse('employee-punch-locations', args=[self.office.pk])

    def test_put_then_get(self):
        response = self.client.put(self.url, {'branch_ids': [self.other_branch.pk], 'project_ids': [str(self.site.pk)]}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        data = self.client.get(self.url).json()['data']
        self.assertEqual({row['kind'] for row in data['locations']}, {'branch', 'project'})
        self.assertIn('SITE1-THUMB', {device['code'] for device in data['devices']})
        self.assertTrue(AuditLog.objects.filter(action='punch_locations_update', object_id=str(self.office.pk)).exists())

    def test_employee_without_permission_cannot_edit(self):
        self.client.force_authenticate(self.labour)
        response = self.client.put(self.url, {'branch_ids': [self.other_branch.pk]}, format='json')
        self.assertEqual(response.status_code, 403)

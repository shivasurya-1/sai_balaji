"""Biometric devices: project-site devices, the MQTT listener's message handling, device admin API and retention."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone as dt_timezone
from io import StringIO

from django.core.cache import cache
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog
from apps.accounts.tests_employee_scope import make_branch
from apps.attendance.models_device import AttendanceDevice, normalise_mac
from apps.attendance.models_device_enrollment import DeviceEnrollment, DeviceInboxMessage
from apps.attendance.services_device_mqtt import (
    OUTCOME_HEARTBEAT, OUTCOME_STORED, OUTCOME_UNKNOWN_DEVICE, handle_message,
)
from apps.attendance.services_device_push import push_punches
from apps.hrms.models_project import Project
from apps.hrms.services_project_sites import assign_to_project

PING_TOPIC = 'Petpooja_Payroll/pingTopic'
MAC_AS_SENT = '78:1C:3C:B6:9:C2'  # the device drops the leading zero of a byte
MAC = '78:1C:3C:B6:09:C2'


def _ping(mac=MAC_AS_SENT, version='2.28') -> bytes:
    return f'{{"Mac_ID":"{mac}","OrgID":1,"code_version":"{version}"}}'.encode()


class NormaliseMacTests(SimpleTestCase):
    def test_accepted_forms(self):
        self.assertEqual(normalise_mac(MAC_AS_SENT), MAC)
        self.assertEqual(normalise_mac('78-1c-3c-b6-09-c2'), MAC)

    def test_rejected_forms(self):
        for value in ('', 'not-a-mac', '78:1C:3C:B6:09', '78:1C:3C:B6:09:C2:00', '78:1C:3C:B6:109:C2', '78:1C:3C:B6:G9:C2'):
            self.assertEqual(normalise_mac(value), '', value)


class _SiteFixture(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.branch = make_branch('DEV-HYD', 'Devices Hyderabad')
        cls.other_branch = make_branch('DEV-VZG', 'Devices Vizag')
        cls.admin = make_user('dev_admin@test.com', employee_id='DEV000', is_superuser=True)
        cls.labour = make_user('dev_lab@test.com', employee_id='DEV001', branch='Devices Hyderabad')
        cls.office = make_user('dev_off@test.com', employee_id='DEV002', branch='Devices Hyderabad')
        cls.site = Project.objects.create(code='SITE-1', name='Site One', branch=cls.branch, start_date=date(2026, 1, 1))
        assign_to_project([cls.labour], cls.site, date(2026, 2, 1), cls.admin)
        cls.site_device = AttendanceDevice.objects.create(
            code='SITE1-THUMB', name='Site 1 thumb', branch=cls.branch, project=cls.site,
            protocol=AttendanceDevice.PROTOCOL_MQTT, mac_address=MAC,
        )
        cls.office_device = AttendanceDevice.objects.create(code='HYD-THUMB', name='Office thumb', branch=cls.branch)


class ProjectDevicePunchTests(_SiteFixture):
    def _push(self, device, code, punch_id):
        return push_punches(device, [{
            'device_punch_id': punch_id, 'employee_code': code, 'punch_type': 'IN',
            'device_time': datetime(2026, 3, 2, 3, 30, tzinfo=dt_timezone.utc),
        }])[0]

    def test_site_device_accepts_worker_assigned_to_the_site(self):
        self.assertEqual(self._push(self.site_device, 'DEV001', 'P1').status, 'accepted')

    def test_site_device_rejects_branch_staff_not_assigned_to_the_site(self):
        result = self._push(self.site_device, 'DEV002', 'P2')
        self.assertEqual(result.status, 'rejected')
        self.assertEqual(self.site_device.punch_logs.get(device_punch_id='P2').reject_reason, 'not_assigned_to_project')

    def test_branch_device_still_serves_its_branch(self):
        self.assertEqual(self._push(self.office_device, 'DEV002', 'P3').status, 'accepted')


class MqttMessageTests(_SiteFixture):
    def setUp(self):
        cache.clear()

    def test_heartbeat_updates_last_seen_and_firmware(self):
        self.assertEqual(handle_message(PING_TOPIC, _ping(version='2.30')), OUTCOME_HEARTBEAT)
        self.site_device.refresh_from_db()
        self.assertIsNotNone(self.site_device.last_seen_at)
        self.assertEqual(self.site_device.firmware_version, '2.30')
        self.assertFalse(DeviceInboxMessage.objects.exists())

    def test_unknown_device_is_noted_once_per_window(self):
        for _ in range(3):
            self.assertEqual(handle_message(PING_TOPIC, _ping(mac='AA:BB:CC:DD:EE:01')), OUTCOME_UNKNOWN_DEVICE)
        self.assertEqual(DeviceInboxMessage.objects.filter(device=None).count(), 1)

    def test_switched_off_device_is_treated_as_unknown(self):
        AttendanceDevice.objects.filter(pk=self.site_device.pk).update(is_active=False)
        self.assertEqual(handle_message(PING_TOPIC, _ping()), OUTCOME_UNKNOWN_DEVICE)

    def test_other_messages_are_kept_for_decoding(self):
        topic = f'1/{MAC_AS_SENT}/output'
        self.assertEqual(handle_message(topic, b'{"anything": 1}'), OUTCOME_STORED)
        message = DeviceInboxMessage.objects.get()
        self.assertEqual(message.device, self.site_device)
        self.assertEqual(message.topic, topic)

    def test_long_and_binary_payloads_are_safe(self):
        self.assertEqual(handle_message('x/y', b'\xff\xfe' + b'a' * 5000), OUTCOME_STORED)
        message = DeviceInboxMessage.objects.get()
        self.assertTrue(message.is_truncated)
        self.assertEqual(len(message.payload), DeviceInboxMessage.MAX_PAYLOAD_CHARS)


class DeviceApiTests(_SiteFixture):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_project_device_takes_the_project_branch(self):
        resp = self.client.post(reverse('attendance-device-list'), {
            'code': 'SITE1-B', 'name': 'Second thumb', 'project': str(self.site.pk),
            'protocol': 'mqtt', 'mac_address': '78-1c-3c-b6-09-c3',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['data']['branch'], self.branch.pk)
        self.assertEqual(resp.data['data']['mac_address'], '78:1C:3C:B6:09:C3')
        self.assertNotIn('api_key', resp.data['data'])
        self.assertTrue(AuditLog.objects.filter(action='device_create', module='attendance_devices').exists())

    def test_project_of_another_branch_is_refused(self):
        resp = self.client.post(reverse('attendance-device-list'), {
            'code': 'BAD', 'name': 'Bad', 'project': str(self.site.pk), 'branch': self.other_branch.pk,
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_mqtt_device_needs_a_unique_mac(self):
        url = reverse('attendance-device-list')
        no_mac = self.client.post(url, {'code': 'M1', 'name': 'M1', 'branch': self.branch.pk, 'protocol': 'mqtt'}, format='json')
        self.assertEqual(no_mac.status_code, 400)
        clash = self.client.post(url, {
            'code': 'M2', 'name': 'M2', 'branch': self.branch.pk, 'protocol': 'mqtt', 'mac_address': MAC_AS_SENT,
        }, format='json')
        self.assertEqual(clash.status_code, 400)

    def test_http_push_device_shows_its_key_once(self):
        resp = self.client.post(reverse('attendance-device-list'), {
            'code': 'PUSH-1', 'name': 'Push', 'branch': self.branch.pk,
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['data']['api_key'])
        detail = self.client.get(reverse('attendance-device-detail', args=[resp.data['data']['id']]))
        self.assertNotIn('api_key', detail.data['data'])

    def test_switch_off_and_list(self):
        resp = self.client.patch(reverse('attendance-device-detail', args=[self.office_device.pk]), {'is_active': False}, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        listed = self.client.get(reverse('attendance-device-list'), {'is_active': 'true'})
        self.assertEqual([row['code'] for row in listed.data['data']['results']], ['SITE1-THUMB'])

    def test_needs_settings_permission(self):
        plain = make_user('dev_plain@test.com', employee_id='DEV010', branch='Devices Hyderabad')
        viewer = make_user('dev_view@test.com', employee_id='DEV011', role=make_role('dev_viewer', permission_codenames=['settings.view']))
        client = APIClient()
        client.force_authenticate(plain)
        self.assertEqual(client.get(reverse('attendance-device-list')).status_code, 403)
        client.force_authenticate(viewer)
        self.assertEqual(client.get(reverse('attendance-device-list')).status_code, 200)
        create = client.post(reverse('attendance-device-list'), {'code': 'X', 'name': 'X', 'branch': self.branch.pk}, format='json')
        self.assertEqual(create.status_code, 403)

    def test_unregistered_devices_are_listed(self):
        cache.clear()
        handle_message(PING_TOPIC, _ping(mac='AA:BB:CC:DD:EE:02'))
        resp = self.client.get(reverse('attendance-device-unregistered'))
        self.assertEqual([row['mac_address'] for row in resp.data['data']['results']], ['AA:BB:CC:DD:EE:02'])


class EnrollmentApiTests(_SiteFixture):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.url = reverse('attendance-device-enrollments', args=[self.site_device.pk])

    def test_register_assigned_worker_and_remove(self):
        resp = self.client.post(self.url, {'employee': str(self.labour.pk), 'status': 'enrolled'}, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['data']['device_user_id'], '1000')       # next free number, not the alphanumeric code
        again = self.client.post(self.url, {'employee': str(self.labour.pk)}, format='json')
        self.assertEqual(again.status_code, 400)

        remove_url = reverse('attendance-device-enrollment-remove', args=[self.site_device.pk, resp.data['data']['id']])
        self.assertEqual(self.client.post(remove_url).status_code, 200)
        enrollment = DeviceEnrollment.objects.get(pk=resp.data['data']['id'])
        self.assertEqual(enrollment.status, DeviceEnrollment.STATUS_REMOVED)
        self.assertIsNotNone(enrollment.removed_at)
        # Removed registrations free the person for a new registration, under a new number (an old one is never reused).
        again = self.client.post(self.url, {'employee': str(self.labour.pk)}, format='json')
        self.assertEqual(again.status_code, 201, again.data)
        self.assertEqual(again.data['data']['device_user_id'], '1001')

    def test_an_existing_thumb_keeps_its_old_number_and_ids_must_be_numbers(self):
        kept = self.client.post(self.url, {'employee': str(self.labour.pk), 'device_user_id': '803', 'status': 'enrolled'}, format='json')
        self.assertEqual(kept.status_code, 201, kept.data)
        self.assertEqual(kept.data['data']['device_user_id'], '803')
        DeviceEnrollment.objects.all().delete()
        letters = self.client.post(self.url, {'employee': str(self.labour.pk), 'device_user_id': 'DEV001'}, format='json')
        self.assertEqual(letters.status_code, 400)

    def test_worker_not_on_the_site_cannot_be_registered(self):
        resp = self.client.post(self.url, {'employee': str(self.office.pk)}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(DeviceEnrollment.objects.exists())


class PurgeDeviceRecordsTests(_SiteFixture):
    def test_purges_only_expired_rows(self):
        old = timezone.now() - timedelta(days=400)
        recent = timezone.now() - timedelta(days=30)
        expired = DeviceEnrollment.objects.create(
            device=self.site_device, employee=self.labour, device_user_id='1', status='removed', removed_at=old,
        )
        kept = DeviceEnrollment.objects.create(
            device=self.site_device, employee=self.labour, device_user_id='2', status='removed', removed_at=recent,
        )
        live = DeviceEnrollment.objects.create(device=self.site_device, employee=self.labour, device_user_id='3', status='enrolled')
        stale_message = DeviceInboxMessage.objects.create(topic='t', payload='p')
        DeviceInboxMessage.objects.filter(pk=stale_message.pk).update(received_at=old)
        DeviceInboxMessage.objects.create(topic='t2', payload='p2')

        call_command('purge_device_records', stdout=StringIO())

        self.assertFalse(DeviceEnrollment.objects.filter(pk=expired.pk).exists())
        self.assertEqual(DeviceEnrollment.objects.filter(pk__in=[kept.pk, live.pk]).count(), 2)
        self.assertEqual(list(DeviceInboxMessage.objects.values_list('topic', flat=True)), ['t2'])


@override_settings(ATTENDANCE_BIOMETRIC_ONLY=True)
class BiometricOnlyTests(_SiteFixture):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.office)

    def test_self_service_punch_is_refused(self):
        from apps.attendance.models import AttendancePunch
        resp = self.client.post(reverse('attendance-punch'), {'punch_type': 'IN'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertIn('biometric device', resp.data['message'])
        self.assertFalse(AttendancePunch.objects.filter(employee=self.office).exists())

    def test_today_tells_the_screen_to_hide_the_button(self):
        resp = self.client.get(reverse('attendance-today'))
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(resp.data['data']['biometric_only'])

    def test_face_id_is_off(self):
        from apps.attendance.services_face_policy import is_mandatory
        self.assertFalse(is_mandatory())

    def test_device_punches_still_accepted(self):
        result = push_punches(self.office_device, [{
            'device_punch_id': 'B1', 'employee_code': 'DEV002', 'punch_type': 'IN',
            'device_time': datetime(2026, 3, 2, 3, 30, tzinfo=dt_timezone.utc),
        }])[0]
        self.assertEqual(result.status, 'accepted')


class PunchIngestTests(_SiteFixture):
    """The HTTPS /push_punch_data endpoint the thumb devices POST to (their own JSON shape)."""
    def setUp(self):
        self.client = APIClient()
        self.url = reverse('device-punch-ingest')

    def _record(self, code, unix, flag='0'):
        return {'o': '29352', 'm': MAC_AS_SENT, 'u': str(unix), 'i': str(code), 'f': flag}

    def test_real_punch_creates_attendance_and_toggles_in_out(self):
        from apps.attendance.models import AttendancePunch
        first = self.client.post(self.url, [self._record('DEV001', 1796041149)], format='json')
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(first.data['summary']['accepted'], 1)
        second = self.client.post(self.url, [self._record('DEV001', 1796041760)], format='json')
        self.assertEqual(second.data['summary']['accepted'], 1)
        types = list(AttendancePunch.objects.filter(employee=self.labour).order_by('punched_at').values_list('punch_type', flat=True))
        self.assertEqual(types, ['IN', 'OUT'])

    def test_a_punch_under_the_device_number_reaches_the_registered_person(self):
        from apps.attendance.models import AttendancePunch
        DeviceEnrollment.objects.create(device=self.site_device, employee=self.labour, device_user_id='803', status='enrolled')
        resp = self.client.post(self.url, [self._record('803', 1796041149)], format='json')
        self.assertEqual(resp.data['summary']['accepted'], 1, resp.data)
        self.assertEqual(AttendancePunch.objects.filter(employee=self.labour).count(), 1)

    def test_a_removed_registration_no_longer_maps_its_number(self):
        DeviceEnrollment.objects.create(device=self.site_device, employee=self.labour, device_user_id='803', status='removed')
        resp = self.client.post(self.url, [self._record('803', 1796041149)], format='json')
        self.assertEqual(resp.data['summary']['rejected'], 1)

    def test_device_status_line_is_ignored(self):
        resp = self.client.post(self.url, [self._record('-24', 1796041008, flag='2')], format='json')
        self.assertEqual(resp.data['summary']['ignored'], 1)
        self.assertEqual(resp.data['summary']['accepted'], 0)

    def test_duplicate_record_is_not_a_second_punch(self):
        row = self._record('DEV001', 1796041149)
        self.client.post(self.url, [row], format='json')
        again = self.client.post(self.url, [row], format='json')
        self.assertEqual(again.data['summary']['duplicate'], 1)

    def test_unknown_device_is_kept_not_lost(self):
        resp = self.client.post(self.url, [{'o': '1', 'm': 'AA:BB:CC:DD:EE:09', 'u': '1796041149', 'i': '5', 'f': '0'}], format='json')
        self.assertEqual(resp.data['summary']['unknown_device'], 1)
        self.assertEqual(DeviceInboxMessage.objects.filter(topic__startswith='push_punch_data/').count(), 1)

    def test_worker_not_on_the_site_is_rejected(self):
        resp = self.client.post(self.url, [self._record('DEV002', 1796041149)], format='json')  # office staff, not on site
        self.assertEqual(resp.data['summary']['rejected'], 1)

    @override_settings(DEVICE_PUNCH_ACCESS_TOKEN='the-secret')
    def test_token_enforced_when_configured(self):
        no_token = self.client.post(self.url, [self._record('DEV001', 1796041149)], format='json')
        self.assertEqual(no_token.status_code, 401)
        ok = self.client.post(self.url, [self._record('DEV001', 1796041149)], format='json', HTTP_ACCESS_TOKEN='the-secret')
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertEqual(ok.data['summary']['accepted'], 1)


class EnrollCommandTests(SimpleTestCase):
    """The enrolment command builders and progress state machine (pure logic, from the 30 Nov capture)."""
    def test_command_builders(self):
        from apps.attendance import services_device_enroll as e
        self.assertEqual(e.build_wake('M'), {'command': '65535', 'macID': ['M']})
        self.assertEqual(e.build_unlock('k', 'M'), {'key': 'k', 'macID': ['M']})
        self.assertEqual(e.build_next_finger('M'), {'command': '253', 'macID': ['M']})
        numeric = e.build_start_enroll('803', 'M', 7)
        self.assertEqual(numeric, {'command': '65523', 'en_id': 803, 'macID': ['M'], 'en_att': 6, 'oid': 7})
        self.assertEqual(e.build_start_enroll('AB1', 'M', 7)['en_id'], 'AB1')  # non-numeric code kept as-is

    def test_classify_matches_device_messages(self):
        from apps.attendance import services_device_enroll as e
        self.assertEqual(e.classify('{"message":"Fingerprint verify successfully"}'), e.MSG_FINGER_DONE)
        self.assertEqual(e.classify('something unrelated'), '')

    def test_first_finger_asks_for_the_next(self):
        from apps.attendance import services_device_enroll as e
        step = e.advance('Fingerprint verify successfully', fingers_done=0, mac='M')
        self.assertEqual(step.status, 'in_progress')
        self.assertEqual(step.fingers_done, 1)
        self.assertEqual(step.publish, {'command': '253', 'macID': ['M']})

    def test_second_finger_completes(self):
        from apps.attendance import services_device_enroll as e
        step = e.advance('Fingerprint verify successfully', fingers_done=1, mac='M')
        self.assertEqual(step.status, 'enrolled')
        self.assertIsNone(step.publish)

    def test_leave_enroll_completes_and_fail_fails(self):
        from apps.attendance import services_device_enroll as e
        self.assertEqual(e.advance('COMMAND_LEAVE_ENROLL', 1, 'M').status, 'enrolled')
        self.assertEqual(e.advance('Fingerprint enrollment fail', 0, 'M').status, 'failed')

    def test_progress_messages_stay_in_progress(self):
        from apps.attendance import services_device_enroll as e
        for text in ('Fingerprint enrollment started', 'Finger data receive', 'Ready for Configuration'):
            self.assertEqual(e.advance(text, 0, 'M').status, 'in_progress')
        self.assertIsNone(e.advance('a heartbeat or punch', 0, 'M'))


class EnrollmentFlowTests(_SiteFixture):
    """Driving a live registration from the device's MQTT status messages."""
    def _pending(self, started=True):
        # "Register on device" marks a registration as running by setting its progress message.
        return DeviceEnrollment.objects.create(
            device=self.site_device, employee=self.labour, device_user_id='803',
            status=DeviceEnrollment.STATUS_PENDING, progress_message='Starting…' if started else '',
        )

    def test_a_thumb_goes_to_the_started_registration_not_the_newest_one_added(self):
        from apps.attendance.services_device_enroll import apply_device_message
        started = self._pending()
        waiting = DeviceEnrollment.objects.create(
            device=self.site_device, employee=self.office, device_user_id='804', status=DeviceEnrollment.STATUS_PENDING,
        )
        apply_device_message(self.site_device, '29352', self._msg('Fingerprint verify successfully'), lambda t, p: None)
        started.refresh_from_db()
        waiting.refresh_from_db()
        self.assertEqual((started.fingers_done, waiting.fingers_done), (1, 0))

    def test_an_added_but_unstarted_registration_ignores_device_messages(self):
        from apps.attendance.services_device_enroll import apply_device_message
        self._pending(started=False)
        self.assertFalse(apply_device_message(self.site_device, '29352', self._msg('Fingerprint verify successfully'), lambda t, p: None))

    def _msg(self, text):
        return f'{{"Mac_ID":"{MAC}","status":true,"message":"{text}"}}'

    def test_two_fingers_complete_the_registration(self):
        from apps.attendance.services_device_enroll import apply_device_message
        enrollment = self._pending()
        sent = []
        publish = lambda topic, payload: sent.append((topic, payload))

        self.assertTrue(apply_device_message(self.site_device, '29352', self._msg('Fingerprint enrollment started'), publish))
        apply_device_message(self.site_device, '29352', self._msg('Fingerprint verify successfully'), publish)
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.fingers_done, 1)
        self.assertEqual(enrollment.status, DeviceEnrollment.STATUS_PENDING)
        self.assertEqual(sent[-1][1], {'command': '253', 'macID': [MAC]})  # asked for the next finger

        apply_device_message(self.site_device, '29352', self._msg('Fingerprint verify successfully'), publish)
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, DeviceEnrollment.STATUS_ENROLLED)
        self.assertIsNotNone(enrollment.enrolled_at)

    def test_failure_marks_failed(self):
        from apps.attendance.services_device_enroll import apply_device_message
        enrollment = self._pending()
        apply_device_message(self.site_device, '29352', self._msg('Fingerprint enrollment fail'), lambda t, p: None)
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, DeviceEnrollment.STATUS_FAILED)

    def test_message_with_no_active_registration_is_ignored(self):
        from apps.attendance.services_device_enroll import apply_device_message
        self.assertFalse(apply_device_message(self.site_device, '29352', self._msg('Fingerprint verify successfully'), lambda t, p: None))

    def test_handle_message_routes_enrolment(self):
        from apps.attendance.services_device_mqtt import OUTCOME_ENROLLMENT, handle_message
        self._pending()
        outcome = handle_message(f'29352/{MAC_AS_SENT}', self._msg('Fingerprint verify successfully').encode(), publish=lambda t, p: None)
        self.assertEqual(outcome, OUTCOME_ENROLLMENT)


@override_settings(DEVICE_ENROLL_CONFIG_KEY='cfg-key', DEVICE_ORG_ID='29352', DEVICE_MQTT_HOST='127.0.0.1')
class EnrollmentStartApiTests(_SiteFixture):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.enrollment = DeviceEnrollment.objects.create(
            device=self.site_device, employee=self.labour, device_user_id='803', status=DeviceEnrollment.STATUS_PENDING,
        )
        self.url = reverse('attendance-device-enrollment-start', args=[self.site_device.pk, self.enrollment.pk])

    def test_start_publishes_the_three_commands(self):
        from unittest.mock import patch
        with patch('apps.attendance.services_device_mqtt.publish_to_broker') as pub:
            resp = self.client.post(self.url)
        self.assertEqual(resp.status_code, 200, resp.data)
        # wake, unlock, start_enroll — three publish calls
        self.assertEqual(pub.call_count, 3)
        commands = [call.args[0][0][1] for call in pub.call_args_list]
        self.assertEqual(commands[0]['command'], '65535')
        self.assertEqual(commands[1]['key'], 'cfg-key')
        self.assertEqual(commands[2]['command'], '65523')
        self.assertEqual(commands[2]['en_id'], 803)

    def test_a_failed_registration_can_be_tried_again_under_the_same_number(self):
        from unittest.mock import patch
        DeviceEnrollment.objects.filter(pk=self.enrollment.pk).update(status=DeviceEnrollment.STATUS_FAILED)
        with patch('apps.attendance.services_device_mqtt.publish_to_broker'):
            resp = self.client.post(self.url)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.enrollment.refresh_from_db()
        self.assertEqual((self.enrollment.status, self.enrollment.device_user_id), (DeviceEnrollment.STATUS_PENDING, '803'))

    def test_cancel_stops_it_counting_as_running(self):
        from unittest.mock import patch
        with patch('apps.attendance.services_device_mqtt.publish_to_broker'):
            self.client.post(self.url)
            self.assertEqual(self.client.delete(self.url).status_code, 200)
        self.enrollment.refresh_from_db()
        self.assertEqual((self.enrollment.status, self.enrollment.progress_message), (DeviceEnrollment.STATUS_PENDING, ''))

    @override_settings(DEVICE_ENROLL_CONFIG_KEY='')
    def test_start_without_config_is_refused(self):
        resp = self.client.post(self.url)
        self.assertEqual(resp.status_code, 400)

    def test_cancel_tells_the_device_to_leave(self):
        from unittest.mock import patch
        with patch('apps.attendance.services_device_mqtt.publish_to_broker') as pub:
            resp = self.client.delete(self.url)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(pub.called)

"""Stage 2 tests: project site geofencing, biometric device real-time processing, 1-yr retention, and project shifts."""
from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from apps.accounts.factories import make_user
from apps.accounts.tests_employee_scope import make_branch
from apps.attendance.models import AttendancePunch, AttendanceRecord, AttendanceSettings, AttendanceWorkingHours
from apps.attendance.models_device import AttendanceDevice
from apps.attendance.models_device_enrollment import DeviceEnrollment
from apps.attendance.services_attendance import AttendanceProcessorService
from apps.attendance.services_biometric_retention import purge_expired_biometric_data
from apps.attendance.services_device_admin import add_enrollment, save_device
from apps.attendance.services_device_push import push_punches
from apps.attendance.services_geofencing import GeofencingService
from apps.hrms.models_leave_rules import LeaveRuleSettings
from apps.hrms.models_project import Project
from apps.hrms.models_project_shift import ProjectShift, ProjectShiftAssignment
from apps.hrms.services_project_sites import assign_to_project


class Stage2AttendanceAndSiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.branch = make_branch('S2-HYD', 'Stage2 Hyderabad')
        cls.branch.latitude = Decimal('17.385044')
        cls.branch.longitude = Decimal('78.486671')
        cls.branch.allowed_radius_meters = 200
        cls.branch.geofencing_enabled = True
        cls.branch.save()

        cls.admin = make_user('s2.admin@example.com', employee_id='S2000', is_superuser=True)
        cls.worker = make_user(
            's2.worker@example.com', employee_id='S2001',
            branch=cls.branch.branch_name, branch_fk=cls.branch,
            date_of_joining=date(2025, 1, 1),
        )
        cls.office = make_user(
            's2.office@example.com', employee_id='S2002',
            branch=cls.branch.branch_name, branch_fk=cls.branch,
            date_of_joining=date(2025, 1, 1),
        )
        cls.site = Project.objects.create(
            code='S2-SITE', name='Stage2 Substation', branch=cls.branch,
            start_date=date(2025, 1, 1),
            latitude=Decimal('17.450000'), longitude=Decimal('78.380000'),
            geofence_radius_meters=150, geofencing_enabled=True,
        )
        assign_to_project([cls.worker], cls.site, date(2025, 2, 1), cls.admin)

    def test_project_site_geofence_enforced_for_site_worker_and_branch_for_office_staff(self):
        # Worker at project site -> allowed; at branch office (far from site) -> rejected with site name.
        at_site = GeofencingService.validate(self.worker, 'office', 17.450000, 78.380000)
        self.assertTrue(at_site.is_allowed)

        at_branch = GeofencingService.validate(self.worker, 'office', 17.385044, 78.486671)
        self.assertFalse(at_branch.is_allowed)
        self.assertIn('Stage2 Substation', at_branch.rejection_message)

        # Office staff (not on a project) still validates against Branch geofence.
        office_ok = GeofencingService.validate(self.office, 'office', 17.385044, 78.486671)
        self.assertTrue(office_ok.is_allowed)

    def test_biometric_device_push_preserves_device_time_and_updates_attendance_record(self):
        device = AttendanceDevice.objects.create(
            code='S2-THUMB', name='Site Thumb', branch=self.branch, project=self.site,
        )
        # Delayed/offline punch from yesterday 09:00 IST (03:30 UTC).
        punch_day = date(2026, 3, 10)
        in_time = datetime(2026, 3, 10, 3, 30, tzinfo=dt_timezone.utc)
        out_time = datetime(2026, 3, 10, 12, 30, tzinfo=dt_timezone.utc)

        res = push_punches(device, [
            {'device_punch_id': 'S2-IN-1', 'employee_code': 'S2001', 'punch_type': 'IN', 'device_time': in_time},
            {'device_punch_id': 'S2-OUT-1', 'employee_code': 'S2001', 'punch_type': 'OUT', 'device_time': out_time},
        ])
        self.assertEqual([r.status for r in res], ['accepted', 'accepted'])
        # punched_at matches device_time (not today's received_at).
        punch = AttendancePunch.objects.filter(employee=self.worker, device_id='S2-THUMB').order_by('punched_at').first()
        self.assertEqual(punch.punched_at, in_time)
        # AttendanceRecord was updated in real time for 2026-03-10.
        record = AttendanceRecord.objects.get(employee=self.worker, date=punch_day)
        self.assertEqual(record.status, AttendanceRecord.STATUS_PRESENT)
        self.assertGreaterEqual(record.total_working_minutes, 480)

    def test_project_shift_assignment_drives_late_and_early_exit(self):
        cfg = AttendanceSettings.objects.filter(is_active=True).first()
        if cfg is None:
            cfg = AttendanceSettings.objects.create(is_active=True)
        wh, _ = AttendanceWorkingHours.objects.get_or_create(
            settings=cfg, defaults={'shift_start': time(9, 30), 'shift_end': time(18, 30), 'grace_period_minutes': 10},
        )
        wh.shift_start = time(9, 30)
        wh.shift_end = time(18, 30)
        wh.grace_period_minutes = 10
        wh.save()

        early_shift = ProjectShift.objects.create(
            project=self.site, name='Morning Site Shift', start_time=time(7, 0), end_time=time(15, 0),
        )
        ProjectShiftAssignment.objects.create(
            employee=self.worker, shift=early_shift, effective_from=date(2026, 3, 1), assigned_by=self.admin,
        )

        tz = timezone.get_current_timezone()
        day = date(2026, 3, 12)
        # Punch in 07:45 IST (late for 07:00 shift even though well before global 09:30!) and out 14:00 (early for 15:00).
        AttendancePunch.objects.create(
            employee=self.worker, branch=self.branch, punch_type='IN',
            punched_at=timezone.make_aware(datetime.combine(day, time(7, 45)), tz),
        )
        AttendancePunch.objects.create(
            employee=self.worker, branch=self.branch, punch_type='OUT',
            punched_at=timezone.make_aware(datetime.combine(day, time(14, 0)), tz),
        )
        rec = AttendanceProcessorService.process_day(self.worker, day)
        self.assertTrue(rec.is_late)
        self.assertTrue(rec.is_early_exit)

    def test_deactivating_device_marks_enrollments_removed_and_purge_respects_retention_setting(self):
        device = AttendanceDevice.objects.create(
            code='S2-RET', name='Retention Thumb', branch=self.branch, project=self.site,
        )
        enr = add_enrollment(self.admin, device, self.worker.pk, 'S2001', DeviceEnrollment.STATUS_ENROLLED, '')
        save_device(self.admin, {'is_active': False}, device=device)
        enr.refresh_from_db()
        self.assertEqual(enr.status, DeviceEnrollment.STATUS_REMOVED)
        self.assertIsNotNone(enr.removed_at)

        # Custom retention = 30 days: an enrolment removed 40 days ago is purged by purge_device_records.
        rules = LeaveRuleSettings.current()
        rules.biometric_retention_days = 30
        rules.save()
        DeviceEnrollment.objects.filter(pk=enr.pk).update(removed_at=timezone.now() - timedelta(days=40))
        out = StringIO()
        call_command('purge_device_records', stdout=out)
        self.assertFalse(DeviceEnrollment.objects.filter(pk=enr.pk).exists())
        # purge_expired_biometric_data runs cleanly and returns enrollments_deleted key.
        res = purge_expired_biometric_data(date.today())
        self.assertIn('enrollments_deleted', res)

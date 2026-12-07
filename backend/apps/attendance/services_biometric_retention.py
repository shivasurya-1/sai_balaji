"""Biometric data retention (requirements 3.2): keep it for LeaveRuleSettings.biometric_retention_days (1 year by default)
after an employee leaves or a device is cancelled, then delete it.

What is deleted: the raw device punch logs (they carry the employee code as the device sent it) and any face data.
What is kept: AttendancePunch and AttendanceRecord — the attendance itself is a payroll record, not biometric data."""
from __future__ import annotations

import logging
from datetime import date, timedelta

from django.db.models import F, Max

logger = logging.getLogger(__name__)


def _exit_dates(today_limit: date) -> dict:
    """Inactive employees whose approved last working day is on or before `today_limit`: employee -> last day."""
    from apps.accounts.models import User
    from apps.hrms.models import SEP_APPROVED, SeparationRequest

    rows = (
        SeparationRequest.objects
        .filter(status=SEP_APPROVED, employee__is_active=False, proposed_last_working_day__gte=F('employee__date_of_joining'))
        .values('employee_id').annotate(last_day=Max('proposed_last_working_day'))
        .filter(last_day__lte=today_limit)
    )
    last_days = {row['employee_id']: row['last_day'] for row in rows}
    return {user: last_days[user.pk] for user in User.objects.filter(pk__in=list(last_days))}


def purge_expired_biometric_data(today: date | None = None) -> dict:
    from django.utils import timezone
    from apps.attendance.models_device import AttendanceDevice, DevicePunchLog
    from apps.attendance.models_device_enrollment import DeviceEnrollment
    from apps.attendance.services_face_lifecycle import purge_face_data_for_employee
    from apps.hrms.models_leave_rules import LeaveRuleSettings

    today = today or date.today()
    retention = LeaveRuleSettings.current().biometric_retention_days
    limit = today - timedelta(days=retention)
    now = timezone.now()

    # Auto-mark still-live enrolments as removed for already-inactive employees or switched-off devices
    # so the 1-year retention clock actually runs and purges them.
    DeviceEnrollment.objects.filter(
        status__in=DeviceEnrollment.LIVE_STATUSES,
        employee__is_active=False,
    ).update(status=DeviceEnrollment.STATUS_REMOVED, removed_at=now)
    DeviceEnrollment.objects.filter(
        status__in=DeviceEnrollment.LIVE_STATUSES,
        device__is_active=False,
    ).update(status=DeviceEnrollment.STATUS_REMOVED, removed_at=now)

    people = punch_logs = enrolments_deleted = 0
    for employee, _last_day in _exit_dates(limit).items():
        deleted, _ = DevicePunchLog.objects.filter(employee_code_raw__iexact=employee.employee_id).delete() if employee.employee_id else (0, {})
        enr_del, _ = DeviceEnrollment.objects.filter(employee=employee).delete()
        purge_face_data_for_employee(employee)
        people += 1
        punch_logs += deleted
        enrolments_deleted += enr_del

    devices = list(AttendanceDevice.objects.filter(is_active=False, updated_at__date__lte=limit).values_list('pk', flat=True))
    device_logs, _ = DevicePunchLog.objects.filter(device_id__in=devices).delete() if devices else (0, {})
    dev_enr_del, _ = DeviceEnrollment.objects.filter(device_id__in=devices).delete() if devices else (0, {})
    enrolments_deleted += dev_enr_del
    result = {
        'employees': people,
        'employee_punch_logs': punch_logs,
        'cancelled_devices': len(devices),
        'device_punch_logs': device_logs,
        'enrollments_deleted': enrolments_deleted,
    }
    logger.info('Biometric retention purge (keep %s days): %s', retention, result)
    return result

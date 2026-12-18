"""Managing biometric devices and their thumb enrolments: every change is written to the audit trail."""
from __future__ import annotations

import logging

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import AuditLog, User
from apps.attendance.models_device import AttendanceDevice
from apps.attendance.models_device_enrollment import DeviceEnrollment, DeviceInboxMessage
from apps.attendance.services_device_mqtt import HEARTBEAT_SUFFIX, find_mac, parse_json
from apps.attendance.services_device_push import device_serves

logger = logging.getLogger(__name__)

AUDIT_MODULE = 'attendance_devices'
_AUDITED_FIELDS = ('code', 'name', 'type', 'protocol', 'branch_id', 'project_id', 'mac_address', 'serial', 'is_active')


class DeviceAdminError(Exception):
    """A request that cannot be carried out, with a message fit to show the user."""


def devices_with_counts():
    live = Q(enrollments__status__in=DeviceEnrollment.LIVE_STATUSES)
    return (
        AttendanceDevice.objects.select_related('branch', 'project')
        .annotate(enrolled_count=Count('enrollments', filter=live))
    )


def _snapshot(device: AttendanceDevice) -> dict:
    return {field: str(getattr(device, field)) if getattr(device, field) is not None else None for field in _AUDITED_FIELDS}


def _audit(actor, action: str, object_id, changes: dict) -> None:
    AuditLog.objects.create(user=actor, action=action, module=AUDIT_MODULE, object_id=str(object_id), changes=changes)


def save_device(actor, values: dict, device: AttendanceDevice | None = None) -> AttendanceDevice:
    is_new = device is None
    before = {} if is_new else _snapshot(device)
    device = device or AttendanceDevice()
    for field, value in values.items():
        setattr(device, field, value)
    with transaction.atomic():
        device.save()
        if not is_new and before.get('is_active') == 'True' and not device.is_active:
            DeviceEnrollment.objects.filter(
                device=device, status__in=DeviceEnrollment.LIVE_STATUSES,
            ).update(status=DeviceEnrollment.STATUS_REMOVED, removed_at=timezone.now())
        after = _snapshot(device)
        changed = {k: {'from': before.get(k), 'to': v} for k, v in after.items() if before.get(k) != v}
        _audit(actor, 'device_create' if is_new else 'device_update', device.pk, changed)
    logger.info('Device %s %s by %s', device.code, 'created' if is_new else 'updated', getattr(actor, 'pk', None))
    return device


def next_device_user_id(device: AttendanceDevice) -> str:
    """The next free numeric ID on `device`: one above the highest number registered there, never below
    DEVICE_USER_ID_START. Removed registrations count as used, so an old number is never handed to someone else."""
    from django.conf import settings

    used = DeviceEnrollment.objects.filter(device=device).values_list('device_user_id', flat=True)
    highest = max((int(value) for value in used if value.isdigit()), default=0)
    return str(max(highest + 1, settings.DEVICE_USER_ID_START))


def add_enrollment(actor, device: AttendanceDevice, employee_pk, device_user_id: str, status: str, note: str):
    employee = User.objects.filter(pk=employee_pk).first()
    if employee is None:
        raise DeviceAdminError('Employee not found.')
    if not device_serves(employee, device, timezone.localdate()):
        where = f'project {device.project.code}' if device.project_id else 'this branch'
        raise DeviceAdminError(f'{where.capitalize()} is not one of {employee.full_name}\'s punch locations (master branch, current '
                               'site or the extra locations on their record), so this device will not accept their punches.')
    device_user_id = (device_user_id or '').strip() or next_device_user_id(device)
    # The thumb devices (MQTT) store numeric IDs only: the vendor app enrols with a number. Other device types keep any ID.
    if device.protocol == AttendanceDevice.PROTOCOL_MQTT and not device_user_id.isdigit():
        raise DeviceAdminError('The ID on this device must be a number (the thumb devices only store numeric IDs).')
    try:
        with transaction.atomic():
            enrollment = DeviceEnrollment.objects.create(
                device=device, employee=employee, device_user_id=device_user_id, status=status, requested_by=actor,
                note=note, enrolled_at=timezone.now() if status == DeviceEnrollment.STATUS_ENROLLED else None,
            )
            _audit(actor, 'device_enrollment_add', device.pk, {
                'employee': employee.employee_id, 'device_user_id': device_user_id, 'status': status,
            })
    except IntegrityError:
        raise DeviceAdminError('This person, or this device ID, is already registered on this device.')
    return enrollment


def remove_enrollment(actor, enrollment: DeviceEnrollment) -> DeviceEnrollment:
    if enrollment.status == DeviceEnrollment.STATUS_REMOVED:
        raise DeviceAdminError('This registration is already removed.')
    with transaction.atomic():
        enrollment.status = DeviceEnrollment.STATUS_REMOVED
        enrollment.removed_at = timezone.now()
        enrollment.save(update_fields=['status', 'removed_at', 'updated_at'])
        _audit(actor, 'device_enrollment_remove', enrollment.device_id, {
            'employee': enrollment.employee.employee_id, 'device_user_id': enrollment.device_user_id,
        })
    return enrollment


def unregistered_devices(limit: int = 50) -> list[dict]:
    """Devices that sent a heartbeat to our broker but are not registered (or are switched off) in the HRMS."""
    known = set(AttendanceDevice.objects.filter(is_active=True).exclude(mac_address=None).values_list('mac_address', flat=True))
    seen: dict[str, dict] = {}
    rows = DeviceInboxMessage.objects.filter(device=None, topic__endswith=HEARTBEAT_SUFFIX).order_by('-received_at')[:500]
    for row in rows:
        mac = find_mac(row.topic, parse_json(row.payload))
        if mac and mac not in known and mac not in seen:
            seen[mac] = {'mac_address': mac, 'last_seen_at': row.received_at}
        if len(seen) >= limit:
            break
    return list(seen.values())

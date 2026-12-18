"""
Phase 6B Task E — the device registry and push endpoint backing. No
`AttendanceDevice`-like model existed before this (Explore confirmed:
biometric support was limited to `AttendancePunch.source='biometric'`
and a free-text `device_id`, with no pairing/registration table).

API authentication for the push endpoint uses a per-device secret key
(`api_key`, a random token) checked by the view itself — a full Phase 4
scoped API-key object (with its own permission-scope model) was not
built in this pass; see PHASE6B_REPORT.md's Task E notes for this
simplification.
"""
from __future__ import annotations

import secrets
import uuid

from django.db import models


def _generate_api_key() -> str:
    return secrets.token_urlsafe(32)


def normalise_mac(value: str) -> str:
    """'78:1c:3c:b6:9:c2' or '78-1C-3C-B6-09-C2' -> '78:1C:3C:B6:09:C2'. Some devices drop the leading zero of a byte,
    so each part is padded. Returns '' when the value is not a 6-byte MAC."""
    parts = (value or '').strip().replace('-', ':').split(':')
    if len(parts) != 6:
        return ''
    try:
        numbers = [int(part, 16) for part in parts]
    except ValueError:
        return ''
    if any(len(part) > 2 or not 0 <= n <= 255 for part, n in zip(parts, numbers)):
        return ''
    return ':'.join(f'{n:02X}' for n in numbers)


class AttendanceDevice(models.Model):
    TYPE_BIOMETRIC = 'biometric'
    TYPE_KIOSK = 'kiosk'
    TYPE_MOBILE_APP = 'mobile_app'
    TYPE_CHOICES = [(TYPE_BIOMETRIC, 'Biometric'), (TYPE_KIOSK, 'Kiosk'), (TYPE_MOBILE_APP, 'Mobile app')]

    # How the device talks to us. HTTP push: the device (or a site connector) POSTs to /attendance/devices/push/ with its
    # api_key. MQTT: the device joins our MQTT broker and the `run_device_mqtt` listener reads its messages; the device is
    # recognised by its MAC address (Petpooja Payroll thumb devices work this way).
    PROTOCOL_HTTP_PUSH = 'http_push'
    PROTOCOL_MQTT = 'mqtt'
    PROTOCOL_CHOICES = [(PROTOCOL_HTTP_PUSH, 'HTTP push'), (PROTOCOL_MQTT, 'MQTT')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=150)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_BIOMETRIC)
    branch = models.ForeignKey('branch.Branch', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    # A device at a project site serves that site's assigned workforce; a device with no project serves its branch.
    project = models.ForeignKey('hrms.Project', on_delete=models.SET_NULL, null=True, blank=True, related_name='devices')
    protocol = models.CharField(max_length=20, choices=PROTOCOL_CHOICES, default=PROTOCOL_HTTP_PUSH)
    # Stored in the canonical form from `normalise_mac` (upper case, two hex digits per byte, colon separated). Used to
    # recognise the device and to prevent duplicates; NEVER to address it.
    mac_address = models.CharField(max_length=17, unique=True, null=True, blank=True)
    # The MAC exactly as the device reports it in its heartbeat (e.g. '78:1C:3C:B6:9:C2'). The device subscribes to
    # `<OrgID>/<this string>/input`, so commands must be addressed with it verbatim. Filled in by the MQTT listener.
    mac_reported = models.CharField(max_length=32, blank=True, default='')
    firmware_version = models.CharField(max_length=30, blank=True, default='')
    serial = models.CharField(max_length=100, blank=True)
    timezone = models.CharField(max_length=50, default='Asia/Kolkata')
    api_key = models.CharField(max_length=64, unique=True, default=_generate_api_key)
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'attendance_devices'
        ordering = ['code']

    def __str__(self):
        return self.code


class DevicePunchLog(models.Model):
    """One row per (device, device_punch_id) pair pushed — the idempotency
    key (Task E.3: 'idempotency (device_id + device punch id)'). Points at
    the real `AttendancePunch` it resulted in, or null if the row was
    rejected (unknown employee, duplicate)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    device = models.ForeignKey(AttendanceDevice, on_delete=models.CASCADE, related_name='punch_logs')
    device_punch_id = models.CharField(max_length=100)
    employee_code_raw = models.CharField(max_length=50, help_text='The employee code as sent by the device, before lookup.')
    punch = models.ForeignKey('attendance.AttendancePunch', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    status = models.CharField(max_length=20, choices=[('accepted', 'Accepted'), ('rejected', 'Rejected'), ('duplicate', 'Duplicate')])
    reject_reason = models.CharField(max_length=255, blank=True)
    device_time = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    clock_skew_seconds = models.IntegerField(null=True, blank=True, help_text='received_at - device_time, in seconds.')
    # Which punch location let an accepted punch in: master_branch, site_assignment or punch_location
    # (services_device_locations.MATCH_*). Blank for rejected rows and for rows logged before this was recorded.
    location_match = models.CharField(max_length=20, blank=True, default='')

    class Meta:
        db_table = 'attendance_device_punch_logs'
        constraints = [models.UniqueConstraint(fields=['device', 'device_punch_id'], name='uniq_device_punch_id')]
        ordering = ['-received_at']

    def __str__(self):
        return f'{self.device_id}:{self.device_punch_id} ({self.status})'

"""
Biometric device enrolments (whose thumb is registered on which device) and the device inbox (messages a device sent that
the listener does not decode yet).

No fingerprint image or template is ever stored here: the template lives only on the device. What is kept is the link
between an employee and the ID the device knows them by, which is what a device punch carries.

Retention (requirements 3.4): an enrolment is kept for 1 year after it is removed (the employee left, or the device was
cancelled), then `purge_device_records` deletes it.
"""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class DeviceEnrollment(models.Model):
    STATUS_PENDING = 'pending'    # asked for; waiting for the person to place their thumb on the device
    STATUS_ENROLLED = 'enrolled'  # the device confirmed the registration
    STATUS_FAILED = 'failed'
    STATUS_REMOVED = 'removed'    # taken off the device (exit, transfer or device cancelled)
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'), (STATUS_ENROLLED, 'Enrolled'), (STATUS_FAILED, 'Failed'), (STATUS_REMOVED, 'Removed'),
    ]
    LIVE_STATUSES = (STATUS_PENDING, STATUS_ENROLLED)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    device = models.ForeignKey('attendance.AttendanceDevice', on_delete=models.CASCADE, related_name='enrollments')
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='device_enrollments')
    device_user_id = models.CharField(max_length=50, help_text='The ID the device knows this person by; device punches carry it.')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    enrolled_at = models.DateTimeField(null=True, blank=True)
    removed_at = models.DateTimeField(null=True, blank=True, db_index=True)
    # Live progress while a registration is running on the device (driven by the device's own status messages).
    fingers_done = models.PositiveSmallIntegerField(default=0)
    progress_message = models.CharField(max_length=255, blank=True, default='')
    # The session running on the device for this row (services_device_enroll_protocol.PHASE_*); '' = none.
    phase = models.CharField(max_length=20, blank=True, default='', db_index=True)
    # Opaque id sent as `oid` with the start-enrolment command; one per session.
    session_oid = models.PositiveIntegerField(null=True, blank=True)
    # "Finger data receive" replies counted for the finger being captured (6 per finger).
    scans_done = models.PositiveSmallIntegerField(default=0)
    note = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'attendance_device_enrollments'
        ordering = ['device', 'device_user_id']
        constraints = [
            # While live, one device ID means one person and one person has one ID on a device.
            models.UniqueConstraint(
                fields=['device', 'device_user_id'], condition=Q(status__in=('pending', 'enrolled')),
                name='uniq_live_enrollment_device_user_id',
            ),
            models.UniqueConstraint(
                fields=['device', 'employee'], condition=Q(status__in=('pending', 'enrolled')),
                name='uniq_live_enrollment_device_employee',
            ),
        ]

    def __str__(self):
        return f'{self.device_id}:{self.device_user_id} ({self.status})'


class DeviceInboxMessage(models.Model):
    """A message a device sent that the listener could not turn into a punch or a status update. Kept so that nothing a
    device sends is lost while its message format is still being learned; purged after `INBOX_RETENTION_DAYS`."""
    INBOX_RETENTION_DAYS = 90
    MAX_PAYLOAD_CHARS = 4000

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    device = models.ForeignKey(
        'attendance.AttendanceDevice', on_delete=models.CASCADE, null=True, blank=True, related_name='inbox_messages',
    )
    topic = models.CharField(max_length=255)
    payload = models.TextField(blank=True, default='')
    is_truncated = models.BooleanField(default=False)
    received_at = models.DateTimeField(auto_now_add=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'attendance_device_inbox'
        ordering = ['-received_at']

    def __str__(self):
        return f'{self.topic} @ {self.received_at:%Y-%m-%d %H:%M}'

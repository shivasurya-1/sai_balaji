"""
Ingesting punches that biometric devices POST over HTTPS to /push_punch_data.

The Petpooja Payroll thumb devices send (observed on our own receiver, 30 Nov 2026):
    POST /push_punch_data   header access_token: <fixed token>
    body: [{"o":"<OrgID>","m":"<MAC>","u":"<unix time>","i":"<employee code>","f":"<flag>"}, ...]

`i` is the ID the device registered the person under (see resolve_device_employee); a non-positive `i` (e.g. "-24") is a device-status line, not a punch. `f` is a flag whose
in/out meaning is not yet confirmed, so the direction is derived by toggling from the person's last punch of the day (the
same rule a web punch uses), and the raw record is kept on the log for later. Each record maps to the SAME
`push_punches` path an HTTP-push device uses, so branch/project eligibility, idempotency and clock-skew all apply.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone as dt_timezone

from django.utils import timezone

from apps.attendance.models_device import AttendanceDevice, normalise_mac
from apps.attendance.models_device_enrollment import DeviceInboxMessage

logger = logging.getLogger(__name__)


class PunchIngestResult:
    __slots__ = ('accepted', 'duplicate', 'rejected', 'ignored', 'unknown_device')

    def __init__(self):
        self.accepted = self.duplicate = self.rejected = self.ignored = self.unknown_device = 0

    def as_dict(self):
        return {
            'accepted': self.accepted, 'duplicate': self.duplicate, 'rejected': self.rejected,
            'ignored': self.ignored, 'unknown_device': self.unknown_device,
        }


def _parse_time(value) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(value), tz=dt_timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _employee_code(value) -> str:
    """The record's employee code, or '' for a device-status line (non-positive or non-numeric `i`)."""
    text = str(value).strip()
    try:
        return text if int(text) > 0 else ''
    except ValueError:
        return text or ''


def _next_punch_type(employee, local_date):
    """Toggle from the person's last punch on `local_date`: after an IN comes an OUT, otherwise an IN."""
    from apps.attendance.models import AttendancePunch

    last = (
        AttendancePunch.objects
        .filter(employee=employee, punched_at__date=local_date)
        .order_by('punched_at', 'created_at').last()
    )
    return AttendancePunch.PUNCH_OUT if last and last.punch_type == AttendancePunch.PUNCH_IN else AttendancePunch.PUNCH_IN


def ingest_punch_records(records: list[dict]) -> PunchIngestResult:
    """Process the device's JSON array. Groups rows by device MAC and feeds each as a normal device punch."""
    from apps.attendance.services_device_push import push_punches, resolve_device_employee

    result = PunchIngestResult()
    for record in records:
        if not isinstance(record, dict):
            result.rejected += 1
            continue
        mac = normalise_mac(str(record.get('m', '')))
        device = AttendanceDevice.objects.filter(mac_address=mac, is_active=True).first() if mac else None
        if device is None:
            result.unknown_device += 1
            _keep_unknown(record, mac)
            continue

        code = _employee_code(record.get('i'))
        device_time = _parse_time(record.get('u'))
        if not code or device_time is None:
            result.ignored += 1  # a device-status line or an unreadable time, not a punch
            continue

        employee = resolve_device_employee(device, code)
        # An IN/OUT is always set; if the employee is unknown, push_punches rejects the row before the type is used.
        # Toggle on the punch's own local date: punches are stored at the device's time, so a backlog synced later still
        # pairs IN/OUT within the day it happened.
        punch_type = _next_punch_type(employee, timezone.localtime(device_time).date()) if employee else 'IN'

        outcome = push_punches(device, [{
            'device_punch_id': f'{mac}:{record.get("u")}:{code}',  # device sends no id; this is stable per punch
            'employee_code': code, 'punch_type': punch_type, 'device_time': device_time,
        }])[0]
        status = outcome.status if outcome.status in ('accepted', 'duplicate', 'rejected') else 'rejected'
        setattr(result, status, getattr(result, status) + 1)
    return result


def _keep_unknown(record: dict, mac: str) -> None:
    """A punch from a device we don't know yet: keep it so an admin can register the device and not lose the punch."""
    import json

    DeviceInboxMessage.objects.create(
        device=None, topic=f'push_punch_data/{mac or "?"}', payload=json.dumps(record)[:DeviceInboxMessage.MAX_PAYLOAD_CHARS],
    )

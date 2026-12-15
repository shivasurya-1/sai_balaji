"""
Fingerprint enrolment driven from our own server: the database and broker side. The protocol itself (commands, replies,
state machine) is in `services_device_enroll_protocol`.

A session is opened by `start_enrollment` (or `start_device_removal`), which records the phase on the DeviceEnrollment and
sends wake + unlock. The MQTT listener then calls `apply_device_message` for every reply, which advances the phase and
sends the next command. Config comes only from settings: DEVICE_ORG_ID, DEVICE_ENROLL_CONFIG_KEY (and the broker login in
services_device_mqtt).
"""
from __future__ import annotations

import logging
import secrets

from apps.attendance.services_device_enroll_protocol import (  # noqa: F401  (re-exported for callers and tests)
    ACTIVE_ENROLL_PHASES, CMD_DELETE_ID, CMD_LEAVE, CMD_START_ENROLL, CMD_VERIFY_FINGER, DEFAULT_SCANS_PER_FINGER,
    FINGERS_PER_PERSON, MSG_TIMEOUT, PHASE_IDLE, PHASE_REMOVE_UNLOCKING, PHASE_UNLOCKING, EnrollStep, Reply, Session,
    advance, build_delete_id, build_leave, build_start_enroll, build_unlock, build_verify_finger, classify, input_topic,
    parse_reply, status_topic,
)

logger = logging.getLogger(__name__)

# Same magnitude as the oids the vendor app was seen sending (and the device accepted). The value itself is opaque.
OID_MAX = 999_999


class EnrollError(Exception):
    """A registration that cannot be started, with a message fit to show the user."""


def topic_mac(device) -> str:
    """The MAC to address the device with: exactly as the device reported it in its heartbeat. Never normalised: the
    device subscribes to `<OrgID>/<its own MAC string>/input`, so '...:09:C2' does not reach a device that says '...:9:C2'."""
    return (device.mac_reported or '').strip()


def _org_id() -> str:
    from django.conf import settings
    return str(settings.DEVICE_ORG_ID or '')


def new_session_oid() -> int:
    """An opaque positive int for one session, not used by another session that is still running."""
    from apps.attendance.models_device_enrollment import DeviceEnrollment

    while True:
        oid = secrets.randbelow(OID_MAX) + 1
        if not DeviceEnrollment.objects.filter(session_oid=oid).exclude(phase=PHASE_IDLE).exists():
            return oid


def active_session(device):
    """The enrolment running a session on `device` (the newest, if somehow more than one), or None."""
    from apps.attendance.models_device_enrollment import DeviceEnrollment

    return DeviceEnrollment.objects.filter(device=device).exclude(phase=PHASE_IDLE).order_by('-updated_at').first()


def _session_of(enrollment) -> Session:
    return Session(
        phase=enrollment.phase, device_user_id=enrollment.device_user_id, oid=enrollment.session_oid,
        fingers_done=enrollment.fingers_done, scans_done=enrollment.scans_done,
    )


def _save_step(enrollment, step: EnrollStep) -> None:
    from django.utils import timezone

    enrollment.phase = step.phase
    enrollment.fingers_done = step.fingers_done
    enrollment.scans_done = step.scans_done
    if step.message is not None:
        enrollment.progress_message = step.message[:255]
    if step.status == 'enrolled':
        enrollment.status = enrollment.STATUS_ENROLLED
        enrollment.enrolled_at = timezone.now()
    elif step.status == 'failed':
        enrollment.status = enrollment.STATUS_FAILED
    enrollment.save(update_fields=[
        'phase', 'fingers_done', 'scans_done', 'progress_message', 'status', 'enrolled_at', 'updated_at',
    ])


def apply_device_message(device, org_id: str, text: str, publish=None) -> bool:
    """A reply arrived from `device` on `<org_id>/<MAC>`. Advance its running session and send the next command(s) with
    publish(topic, payload_dict). Returns True if the reply belonged to the session (it is then not kept in the inbox).
    Never raises for an unexpected reply: it is logged and ignored."""
    enrollment = active_session(device)
    if enrollment is None:
        return False
    step = advance(parse_reply(text), _session_of(enrollment), topic_mac(device))
    if step is None:
        return False
    if step.note:
        level = logging.WARNING if MSG_TIMEOUT in text else logging.INFO
        logger.log(level, 'Device %s, registration %s: %s. A device stuck in enrolment is cleared by power-cycling it.',
                   device.code, enrollment.pk, step.note)
        return True
    _save_step(enrollment, step)
    if step.status == 'failed':
        logger.warning('Device %s: registration of ID %s failed: %s', device.code, enrollment.device_user_id, step.message)
    if publish is not None and step.publish:
        topic = input_topic(org_id or _org_id(), topic_mac(device))
        for payload in step.publish:
            publish(topic, payload)
    return True


def _check_can_talk(device) -> None:
    from django.conf import settings

    if device.protocol != device.PROTOCOL_MQTT:
        raise EnrollError('This device is not an MQTT thumb device, so it cannot be enrolled from here.')
    if not topic_mac(device):
        raise EnrollError('The device has not reported in yet. Wait until it shows as online, then try again.')
    if not settings.DEVICE_ENROLL_CONFIG_KEY or not _org_id():
        raise EnrollError('Fingerprint enrolment is not configured on the server (enrol key / org id).')


def _open_session(device, enrollment, phase: str, publish, fields: dict) -> None:
    """Record the session as open BEFORE publishing (so the listener finds it when the device answers), then send wake +
    unlock. If the broker cannot be reached the session is closed again and the error re-raised."""
    from django.conf import settings

    mac = topic_mac(device)
    enrollment.phase = phase
    for name, value in fields.items():
        setattr(enrollment, name, value)
    enrollment.save(update_fields=['phase', *fields, 'updated_at'])
    topic = input_topic(_org_id(), mac)
    try:
        publish(topic, build_leave(mac))
        publish(topic, build_unlock(settings.DEVICE_ENROLL_CONFIG_KEY, mac))
    except Exception:
        enrollment.phase = PHASE_IDLE
        enrollment.save(update_fields=['phase', 'updated_at'])
        raise


def start_enrollment(device, enrollment, publish) -> None:
    """Begin a live registration of `enrollment` on the device. Raises EnrollError if it cannot be started."""
    _check_can_talk(device)
    _open_session(device, enrollment, PHASE_UNLOCKING, publish, {
        'session_oid': new_session_oid(), 'fingers_done': 0, 'scans_done': 0, 'progress_message': 'Waking the device…',
    })


def start_device_removal(device, enrollment, publish) -> None:
    """Delete `enrollment.device_user_id` from the device (wake, unlock, 65534, leave). Raises EnrollError if the device
    cannot be addressed."""
    _check_can_talk(device)
    _open_session(device, enrollment, PHASE_REMOVE_UNLOCKING, publish, {'session_oid': new_session_oid(), 'scans_done': 0})


def cancel_enrollment(device, publish) -> None:
    """Tell the device to leave enrolment mode. The caller closes the session (phase '')."""
    mac = topic_mac(device)
    if mac:
        publish(input_topic(_org_id(), mac), build_leave(mac))

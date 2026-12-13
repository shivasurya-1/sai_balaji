"""
Fingerprint enrolment driven from our own server (replacing the vendor's admin app).

Built from ONE observed enrolment of a Petpooja Payroll device (30 Nov 2026). The vendor app, an MQTT client on the same
broker, drove this sequence on the device's command topic `<OrgID>/<MAC>/input`:

    1. {"command":"65535","macID":[MAC]}                               wake / leave any current mode
    2. {"key":"<config key>","macID":[MAC]}                            unlock config; device replies "Ready for Configuration"
    3. {"command":"65523","en_id":<emp code>,"macID":[MAC],"en_att":6,"oid":<n>}   start enrolment of one finger
    4. {"command":"253","macID":[MAC]}                                 advance to / confirm the next finger

The device answers on its status topic `<OrgID>/<MAC>`:
    "Ready for Configuration" · "Fingerprint enrollment started" · "Finger data receive" (several) ·
    "Fingerprint verify successfully" (one finger done) · "COMMAND_LEAVE_ENROLL" (finished) ·
    "Fingerprint enrollment fail" (error).

Two fingers are taken per person. The `key` and `oid` are not yet confirmed to be constant across accounts/sessions, so
they are configuration, not literals, and this must be tested against a live device before production use. These helpers
are pure (build dict payloads / read status text) so they can be unit-tested without a device or a broker.
"""
from __future__ import annotations

from dataclasses import dataclass

CMD_WAKE = '65535'
CMD_START_ENROLL = '65523'
CMD_NEXT_FINGER = '253'
DEFAULT_SCANS_PER_FINGER = 6
FINGERS_PER_PERSON = 2

# Status messages the device sends back (substring match; the device wraps them in its own JSON).
MSG_READY = 'Ready for Configuration'
MSG_STARTED = 'Fingerprint enrollment started'
MSG_FINGER_DATA = 'Finger data receive'
MSG_FINGER_DONE = 'Fingerprint verify successfully'
MSG_COMPLETE = 'COMMAND_LEAVE_ENROLL'
MSG_FAILED = 'Fingerprint enrollment fail'


def input_topic(org_id: str, mac: str) -> str:
    return f'{org_id}/{mac}/input'


def status_topic(org_id: str, mac: str) -> str:
    return f'{org_id}/{mac}'


def build_wake(mac: str) -> dict:
    return {'command': CMD_WAKE, 'macID': [mac]}


def build_unlock(config_key: str, mac: str) -> dict:
    return {'key': config_key, 'macID': [mac]}


def build_start_enroll(employee_code, mac: str, oid, scans: int = DEFAULT_SCANS_PER_FINGER) -> dict:
    # en_id is sent as a number by the vendor app; fall back to the string if the code is not numeric.
    try:
        en_id = int(employee_code)
    except (TypeError, ValueError):
        en_id = employee_code
    return {'command': CMD_START_ENROLL, 'en_id': en_id, 'macID': [mac], 'en_att': scans, 'oid': oid}


def build_next_finger(mac: str) -> dict:
    return {'command': CMD_NEXT_FINGER, 'macID': [mac]}


@dataclass
class EnrollStep:
    """What the state machine decided for one incoming device message."""
    status: str                 # 'in_progress' | 'enrolled' | 'failed'
    fingers_done: int
    publish: dict | None = None  # a command to send the device next, or None
    message: str = ''


def classify(text: str) -> str:
    """Map a device status message to one of our markers, or '' if it is not an enrolment message."""
    for marker in (MSG_READY, MSG_STARTED, MSG_FINGER_DATA, MSG_FINGER_DONE, MSG_COMPLETE, MSG_FAILED):
        if marker in text:
            return marker
    return ''


def advance(text: str, fingers_done: int, mac: str) -> EnrollStep | None:
    """Given a device status message during an active enrolment, return the next step, or None if the message is not
    part of enrolment. `fingers_done` is how many fingers have been confirmed so far.

    - a finger confirmed ("verify successfully") and fewer than FINGERS_PER_PERSON done -> ask for the next finger;
    - the last finger confirmed, or COMMAND_LEAVE_ENROLL -> enrolled;
    - "enrollment fail" -> failed.
    """
    marker = classify(text)
    if marker == MSG_FINGER_DONE:
        fingers_done += 1
        if fingers_done >= FINGERS_PER_PERSON:
            return EnrollStep('enrolled', fingers_done, message='Both fingers registered.')
        return EnrollStep('in_progress', fingers_done, publish=build_next_finger(mac), message='Finger registered; capture the next one.')
    if marker == MSG_COMPLETE:
        return EnrollStep('enrolled', max(fingers_done, 1), message='Enrolment completed.')
    if marker == MSG_FAILED:
        return EnrollStep('failed', fingers_done, message='The device reported an enrolment failure.')
    if marker in (MSG_STARTED, MSG_FINGER_DATA, MSG_READY):
        return EnrollStep('in_progress', fingers_done, message='Enrolment in progress; keep pressing the finger.')
    return None


def apply_device_message(device, org_id: str, text: str, publish=None) -> bool:
    """A status message arrived from `device` during an active registration. Advance the live DeviceEnrollment and, if a
    follow-up command is due and `publish` is given, send it (publish(topic, payload_dict)). Returns True if the message
    was part of an enrolment, False otherwise. Safe to call for every status message."""
    from django.utils import timezone

    from apps.attendance.models_device_enrollment import DeviceEnrollment

    # Only the registration actually started on this device ("Register on device" sets its progress message); a pending
    # person merely added to the list must not receive another person's thumb. The newest started one wins.
    enrollment = (
        DeviceEnrollment.objects
        .filter(device=device, status=DeviceEnrollment.STATUS_PENDING).exclude(progress_message='')
        .order_by('-updated_at').first()
    )
    if enrollment is None:
        return False
    step = advance(text, enrollment.fingers_done, _mac_of(device))
    if step is None:
        return False

    enrollment.fingers_done = step.fingers_done
    enrollment.progress_message = step.message[:255]
    if step.status == 'enrolled':
        enrollment.status = DeviceEnrollment.STATUS_ENROLLED
        enrollment.enrolled_at = timezone.now()
    elif step.status == 'failed':
        enrollment.status = DeviceEnrollment.STATUS_FAILED
    enrollment.save(update_fields=['fingers_done', 'progress_message', 'status', 'enrolled_at', 'updated_at'])

    if step.publish is not None and publish is not None:
        publish(input_topic(org_id, _mac_of(device)), step.publish)
    return True


def _mac_of(device) -> str:
    return device.mac_address or ''


class EnrollError(Exception):
    """A registration that cannot be started, with a message fit to show the user."""


def _org_id() -> str:
    from django.conf import settings
    return str(settings.DEVICE_ORG_ID or '')


def start_commands(device, employee_code, oid) -> list[tuple[str, dict]]:
    """The (topic, payload) commands that begin a registration, in order: wake, unlock config, start enrolment."""
    from django.conf import settings

    mac = _mac_of(device)
    topic = input_topic(_org_id(), mac)
    return [
        (topic, build_wake(mac)),
        (topic, build_unlock(settings.DEVICE_ENROLL_CONFIG_KEY, mac)),
        (topic, build_start_enroll(employee_code, mac, oid)),
    ]


def start_enrollment(device, enrollment, publish) -> None:
    """Begin a live registration on the device for `enrollment` (a pending DeviceEnrollment). `publish(topic, dict)`
    sends each command. Raises EnrollError if the server is not configured for enrolment."""
    from django.conf import settings

    if device.protocol != device.PROTOCOL_MQTT or not _mac_of(device):
        raise EnrollError('This device is not an MQTT thumb device, so it cannot be enrolled from here.')
    if not settings.DEVICE_ENROLL_CONFIG_KEY or not _org_id():
        raise EnrollError('Fingerprint enrolment is not configured on the server (enrol key / org id).')

    # oid is an operation id the vendor app sends; its exact use is unconfirmed, so a per-registration value is used.
    oid = enrollment.created_at.strftime('%H%M%S') if enrollment.created_at else '0'
    for topic, payload in start_commands(device, enrollment.device_user_id, int(oid)):
        publish(topic, payload)


def cancel_enrollment(device, publish) -> None:
    """Tell the device to leave enrolment mode."""
    if _mac_of(device):
        publish(input_topic(_org_id(), _mac_of(device)), build_wake(_mac_of(device)))

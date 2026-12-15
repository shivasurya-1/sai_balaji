"""
The Petpooja Payroll / Attendo fingerprint device's enrolment protocol, as pure functions (no database, no broker).

Confirmed by a live capture on 15 Dec 2026 (enrolment proven end-to-end from our own broker). Commands go to
`<OrgID>/<MAC>/input`; the device answers on `<OrgID>/<MAC>`. `<MAC>` is the string the device reports in its heartbeat,
used VERBATIM (e.g. "78:1C:3C:B6:9:C2", one-digit byte): the device subscribes to exactly that topic.

    1. {"command":"65535","macID":[MAC]}                                      wake / leave any current mode
    2. {"key":"<config key>","macID":[MAC]}                                   -> "Ready for Configuration"
    3. {"command":"65534","macID":[MAC],"empId":[<id>]}                       -> "Delete ID Success"
    4. {"command":"65523","en_id":<id>,"macID":[MAC],"en_att":6,"oid":<n>}    -> "Fingerprint enrollment started"
    5. six "Finger data receive", then {"command":"253","macID":[MAC]}        -> "Fingerprint verify successfully"
    6. step 5 again for the second finger, then {"command":"65535",...}       -> "COMMAND_LEAVE_ENROLL"
Removal is steps 1-3 then 65535.

`oid` is opaque: any positive int, one per session. The finger count is the number of 253 cycles before the final 65535.
Errors come as status:false: error_code 5 "Finger Print Already Exists" (that physical finger is enrolled under another
id), error_code 1 "Fingerprint enrollment fail". A device whose earlier session was abandoned emits
"W: MQTT Enrollment 2min Timeout", and a stale session can emit COMMAND_LEAVE_ENROLL: both are ignored outside the state
they belong to. Power-cycling the device clears a stuck enrolment.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

CMD_LEAVE = '65535'            # wake / leave enrolment
CMD_DELETE_ID = '65534'
CMD_START_ENROLL = '65523'
CMD_VERIFY_FINGER = '253'
DEFAULT_SCANS_PER_FINGER = 6
FINGERS_PER_PERSON = 2

MSG_READY = 'Ready for Configuration'
MSG_DELETED = 'Delete ID Success'
MSG_STARTED = 'Fingerprint enrollment started'
MSG_FINGER_DATA = 'Finger data receive'
MSG_FINGER_DONE = 'Fingerprint verify successfully'
MSG_LEFT = 'COMMAND_LEAVE_ENROLL'
MSG_FAILED = 'Fingerprint enrollment fail'
MSG_ALREADY_EXISTS = 'Finger Print Already Exists'
MSG_TIMEOUT = 'MQTT Enrollment 2min Timeout'
_MARKERS = (
    MSG_READY, MSG_DELETED, MSG_STARTED, MSG_FINGER_DATA, MSG_FINGER_DONE, MSG_LEFT, MSG_FAILED, MSG_ALREADY_EXISTS,
    MSG_TIMEOUT,
)

ERROR_ENROLL_FAILED = 1
ERROR_ALREADY_EXISTS = 5
ERROR_MESSAGES = {
    ERROR_ALREADY_EXISTS: 'This finger is already registered on the device under another ID. Remove that registration, '
                          'or use a different finger, and try again.',
    ERROR_ENROLL_FAILED: 'The device could not capture the fingerprint. Try again, pressing the finger flat and firmly.',
}

# DeviceEnrollment.phase values; '' = no session running on the device.
PHASE_IDLE = ''
PHASE_UNLOCKING = 'unlocking'                # wake + key sent, waiting for "Ready for Configuration"
PHASE_DELETING = 'deleting'                  # 65534 sent, waiting for "Delete ID Success"
PHASE_ENROLLING = 'enrolling'                # 65523 sent, counting "Finger data receive"
PHASE_VERIFYING = 'verifying'                # 253 sent, waiting for "Fingerprint verify successfully"
PHASE_LEAVING = 'leaving'                    # final 65535 sent, waiting for COMMAND_LEAVE_ENROLL
PHASE_REMOVE_UNLOCKING = 'remove_unlocking'  # removal: wake + key sent
PHASE_REMOVE_DELETING = 'remove_deleting'    # removal: 65534 sent
ACTIVE_ENROLL_PHASES = (PHASE_ENROLLING, PHASE_VERIFYING)


def input_topic(org_id: str, mac: str) -> str:
    return f'{org_id}/{mac}/input'


def status_topic(org_id: str, mac: str) -> str:
    return f'{org_id}/{mac}'


def _id_value(device_user_id):
    # The vendor app sends ids as numbers; a non-numeric id is kept as-is rather than failing.
    try:
        return int(device_user_id)
    except (TypeError, ValueError):
        return device_user_id


def build_leave(mac: str) -> dict:
    return {'command': CMD_LEAVE, 'macID': [mac]}


def build_unlock(config_key: str, mac: str) -> dict:
    return {'key': config_key, 'macID': [mac]}


def build_delete_id(device_user_id, mac: str) -> dict:
    return {'command': CMD_DELETE_ID, 'macID': [mac], 'empId': [_id_value(device_user_id)]}


def build_start_enroll(device_user_id, mac: str, oid: int, scans: int = DEFAULT_SCANS_PER_FINGER) -> dict:
    return {'command': CMD_START_ENROLL, 'en_id': _id_value(device_user_id), 'macID': [mac], 'en_att': scans, 'oid': oid}


def build_verify_finger(mac: str) -> dict:
    return {'command': CMD_VERIFY_FINGER, 'macID': [mac]}


@dataclass
class Reply:
    marker: str = ''               # one of the MSG_* markers, or ''
    ok: bool | None = None         # the reply's "status" flag, when present
    error_code: int | None = None
    text: str = ''


def classify(text: str) -> str:
    """The MSG_* marker in a device reply, or '' if it is not an enrolment message."""
    return next((marker for marker in _MARKERS if marker in text), '')


def parse_reply(text: str) -> Reply:
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    data = data if isinstance(data, dict) else {}
    is_ok = data.get('status')
    if isinstance(is_ok, str):
        is_ok = {'true': True, 'false': False}.get(is_ok.strip().lower())
    elif not isinstance(is_ok, bool):
        is_ok = None
    try:
        code = int(data['error_code']) if data.get('error_code') not in (None, '') else None
    except (TypeError, ValueError):
        code = None
    return Reply(marker=classify(text), ok=is_ok, error_code=code, text=str(data.get('message') or text)[:200])


def failure_message(reply: Reply) -> str:
    if reply.error_code in ERROR_MESSAGES:
        return ERROR_MESSAGES[reply.error_code]
    if reply.marker == MSG_ALREADY_EXISTS:
        return ERROR_MESSAGES[ERROR_ALREADY_EXISTS]
    if reply.marker == MSG_FAILED:
        return ERROR_MESSAGES[ERROR_ENROLL_FAILED]
    suffix = f' (error {reply.error_code})' if reply.error_code is not None else ''
    return f'The device reported an enrolment failure{suffix}: {reply.text}'[:255]


@dataclass
class Session:
    """The part of a DeviceEnrollment the state machine reads."""
    phase: str
    device_user_id: str
    oid: int | None = None
    fingers_done: int = 0
    scans_done: int = 0


@dataclass
class EnrollStep:
    """What to do with one reply. `status` None leaves the enrolment status alone; `message` None leaves the progress
    message alone; `publish` lists the commands to send next, in order. A step with a `note` changes nothing: the reply
    was recognised but deliberately ignored (logged)."""
    phase: str
    fingers_done: int
    scans_done: int
    status: str | None = None      # None | 'enrolled' | 'failed'
    message: str | None = None
    publish: list = field(default_factory=list)
    note: str = ''


def _ignore(s: Session, what: str) -> EnrollStep:
    return EnrollStep(s.phase, s.fingers_done, s.scans_done, note=f'{what} while {s.phase or "idle"}; ignored')


def _place_finger(fingers_done: int) -> str:
    return f'Place finger {fingers_done + 1} of {FINGERS_PER_PERSON} on the device.'


def _start_enroll(s: Session, mac: str) -> EnrollStep:
    return EnrollStep(PHASE_ENROLLING, 0, 0, message=_place_finger(0),
                      publish=[build_start_enroll(s.device_user_id, mac, s.oid)])


def _on_error(reply: Reply, s: Session, mac: str) -> EnrollStep:
    # status:false is a failure only while actively enrolling.
    if s.phase in ACTIVE_ENROLL_PHASES:
        return EnrollStep(PHASE_IDLE, s.fingers_done, 0, status='failed', message=failure_message(reply),
                          publish=[build_leave(mac)])
    if s.phase == PHASE_DELETING:          # the id was not on the device: nothing to delete, carry on
        return _start_enroll(s, mac)
    if s.phase == PHASE_REMOVE_DELETING:
        return EnrollStep(PHASE_IDLE, s.fingers_done, 0, publish=[build_leave(mac)])
    return _ignore(s, 'status:false')


def _on_ready(s: Session, mac: str) -> EnrollStep:
    if s.phase == PHASE_UNLOCKING:
        return EnrollStep(PHASE_DELETING, 0, 0, message=f'Device ready; clearing ID {s.device_user_id}…',
                          publish=[build_delete_id(s.device_user_id, mac)])
    if s.phase == PHASE_REMOVE_UNLOCKING:
        return EnrollStep(PHASE_REMOVE_DELETING, s.fingers_done, 0, publish=[build_delete_id(s.device_user_id, mac)])
    return _ignore(s, MSG_READY)


def _on_deleted(s: Session, mac: str) -> EnrollStep:
    if s.phase == PHASE_DELETING:
        return _start_enroll(s, mac)
    if s.phase == PHASE_REMOVE_DELETING:
        return EnrollStep(PHASE_IDLE, s.fingers_done, 0, publish=[build_leave(mac)])
    return _ignore(s, MSG_DELETED)


def _on_finger_data(s: Session, mac: str) -> EnrollStep:
    if s.phase != PHASE_ENROLLING:
        return _ignore(s, MSG_FINGER_DATA)
    scans, finger = s.scans_done + 1, s.fingers_done + 1
    if scans == DEFAULT_SCANS_PER_FINGER:
        return EnrollStep(PHASE_VERIFYING, s.fingers_done, scans, message=f'Finger {finger}: verifying…',
                          publish=[build_verify_finger(mac)])
    return EnrollStep(PHASE_ENROLLING, s.fingers_done, scans,
                      message=f'Finger {finger}: scan {scans} of {DEFAULT_SCANS_PER_FINGER}; lift and press again.')


def _on_finger_done(s: Session, mac: str) -> EnrollStep:
    if s.phase not in ACTIVE_ENROLL_PHASES:
        return _ignore(s, MSG_FINGER_DONE)
    fingers = s.fingers_done + 1
    if fingers >= FINGERS_PER_PERSON:
        # The templates are on the device now; the final 65535 only takes it out of enrolment mode.
        return EnrollStep(PHASE_LEAVING, fingers, 0, status='enrolled', message='Both fingers registered.',
                          publish=[build_leave(mac)])
    return EnrollStep(PHASE_ENROLLING, fingers, 0, message=f'Finger {fingers} registered. {_place_finger(fingers)}')


def _on_left(s: Session) -> EnrollStep:
    if s.phase != PHASE_LEAVING:           # stale sessions emit it too
        return _ignore(s, MSG_LEFT)
    return EnrollStep(PHASE_IDLE, s.fingers_done, 0, message='Registration complete.')


def advance(reply: Reply, s: Session, mac: str) -> EnrollStep | None:
    """The next step for `reply` in session `s`, or None if the reply is not an enrolment message."""
    is_error = reply.ok is False or reply.marker in (MSG_FAILED, MSG_ALREADY_EXISTS)
    if reply.marker == MSG_TIMEOUT:
        return _ignore(s, 'device 2-minute enrolment timeout (an earlier session was abandoned)')
    if reply.marker == MSG_LEFT:
        return _on_left(s)
    if is_error:
        return _on_error(reply, s, mac)
    handlers = {
        MSG_READY: _on_ready, MSG_DELETED: _on_deleted, MSG_FINGER_DATA: _on_finger_data, MSG_FINGER_DONE: _on_finger_done,
    }
    if reply.marker in handlers:
        return handlers[reply.marker](s, mac)
    if reply.marker == MSG_STARTED:
        if s.phase != PHASE_ENROLLING:
            return _ignore(s, MSG_STARTED)
        return EnrollStep(s.phase, s.fingers_done, s.scans_done, message=_place_finger(s.fingers_done))
    return None

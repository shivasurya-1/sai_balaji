"""
What the MQTT listener (`manage.py run_device_mqtt`) does with each message a biometric device sends.

Known today (Petpooja Payroll thumb devices, firmware 2.28; enrolment confirmed by a live capture on 15 Dec 2026):
- every ~15 s the device publishes `Petpooja_Payroll/pingTopic` with {"Mac_ID", "OrgID", "code_version"};
- it subscribes to `<OrgID>/<MAC>/input` for commands and answers on `<OrgID>/<MAC>`, where <MAC> is its own string
  from the heartbeat, verbatim (it drops leading zeros: '78:1C:3C:B6:9:C2'). The heartbeat stores that string on the
  device (`mac_reported`); `normalise_mac` is only used to look the device up.

The punch message and the enrolment command have not been observed yet. Until they are, every message that is not a
heartbeat is kept in the device inbox (DeviceInboxMessage) so that nothing a device sends is lost; once the punch format
is known it is decoded here and handed to `services_device_push.push_punches`, the same path as an HTTP push.
"""
from __future__ import annotations

import json
import uuid
import logging
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from apps.attendance.models_device import AttendanceDevice, normalise_mac
from apps.attendance.models_device_enrollment import DeviceInboxMessage

logger = logging.getLogger(__name__)

OUTCOME_HEARTBEAT = 'heartbeat'
OUTCOME_UNKNOWN_DEVICE = 'unknown_device'
OUTCOME_STORED = 'stored'
OUTCOME_ENROLLMENT = 'enrollment'

HEARTBEAT_SUFFIX = 'pingTopic'
# A heartbeat arrives every ~15 s per device; write "last seen" at most this often to spare the database.
LAST_SEEN_WRITE_INTERVAL = timedelta(seconds=60)
# An unregistered device keeps sending heartbeats; note it in the inbox at most once in this window.
UNKNOWN_DEVICE_NOTE_SECONDS = 3600
_MAC_KEYS = ('Mac_ID', 'mac_id', 'MAC', 'mac')


def publish_to_broker(items: list) -> None:
    """Open a short-lived connection to the device broker and publish each (topic, payload_dict), then disconnect.
    Used by the enrolment API to send a device its starting commands. Raises if the broker is unreachable."""
    import json

    import paho.mqtt.client as mqtt
    from django.conf import settings

    if not settings.DEVICE_MQTT_HOST:
        raise RuntimeError('DEVICE_MQTT_HOST is not set; cannot reach the devices.')
    # A unique client id per call: the broker drops an older connection that reuses an id, so a fixed one made two HR users
    # starting registrations at the same moment knock each other's commands off.
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f'hrms-enroll-{uuid.uuid4().hex[:12]}', clean_session=True)
    if settings.DEVICE_MQTT_USERNAME:
        client.username_pw_set(settings.DEVICE_MQTT_USERNAME, settings.DEVICE_MQTT_PASSWORD or None)
    client.connect(settings.DEVICE_MQTT_HOST, settings.DEVICE_MQTT_PORT, keepalive=30)
    client.loop_start()
    try:
        for topic, payload in items:
            client.publish(topic, json.dumps(payload), qos=1).wait_for_publish(timeout=5)
    finally:
        client.loop_stop()
        client.disconnect()


def parse_json(text: str) -> dict:
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def find_reported_mac(topic: str, data: dict) -> str:
    """The device's MAC exactly as it sent it (e.g. '78:1C:3C:B6:9:C2'), from the message body, else from a topic part
    such as `<OrgID>/<MAC>/...`. '' if none. This is the form the device must be addressed with."""
    candidates = [str(data.get(key, '') or '') for key in _MAC_KEYS] + topic.split('/')
    for candidate in candidates:
        candidate = candidate.strip()
        if normalise_mac(candidate):
            return candidate
    return ''


def find_mac(topic: str, data: dict) -> str:
    """The device's MAC in canonical form (for lookup and de-duplication only, never for addressing). '' if none."""
    return normalise_mac(find_reported_mac(topic, data))


def _store(topic: str, text: str, device) -> None:
    limit = DeviceInboxMessage.MAX_PAYLOAD_CHARS
    DeviceInboxMessage.objects.create(
        device=device, topic=topic[:255], payload=text[:limit], is_truncated=len(text) > limit,
    )


def _record_heartbeat(device: AttendanceDevice, data: dict, reported_mac: str) -> None:
    now = timezone.now()
    firmware = str(data.get('code_version', '') or '')[:30]
    fields = []
    if reported_mac and reported_mac != device.mac_reported:
        # Kept verbatim: commands to the device are addressed with this exact string.
        device.mac_reported = reported_mac[:32]
        fields.append('mac_reported')
    if device.last_seen_at is None or now - device.last_seen_at >= LAST_SEEN_WRITE_INTERVAL:
        device.last_seen_at = now
        fields.append('last_seen_at')
    if firmware and firmware != device.firmware_version:
        device.firmware_version = firmware
        fields.append('firmware_version')
    if fields:
        device.save(update_fields=fields + ['updated_at'])


def handle_message(topic: str, payload: bytes, publish=None) -> str:
    """Process one MQTT message. Returns one of the OUTCOME_* values (used by the listener's log and by tests).
    `publish(topic, payload_dict)`, when given, lets enrolment send the device its next command."""
    text = payload.decode('utf-8', errors='replace')
    data = parse_json(text)
    reported_mac = find_reported_mac(topic, data)
    mac = normalise_mac(reported_mac)
    device = (
        AttendanceDevice.objects.filter(mac_address=mac, is_active=True, protocol=AttendanceDevice.PROTOCOL_MQTT).first()
        if mac else None
    )

    if topic.endswith(HEARTBEAT_SUFFIX):
        if device is not None:
            _record_heartbeat(device, data, reported_mac)
            return OUTCOME_HEARTBEAT
        # Not registered (or switched off) in the HRMS: note it now and then, so an admin can see it and register it.
        if mac and cache.add(f'device-mqtt-unknown:{mac}', 1, UNKNOWN_DEVICE_NOTE_SECONDS):
            logger.info('Heartbeat from a device that is not registered: %s', mac)
            _store(topic, text, None)
        return OUTCOME_UNKNOWN_DEVICE

    # A device status message (its own topic, not /input). If a registration is running, drive it.
    if device is not None and not topic.endswith('/input'):
        from apps.attendance.services_device_enroll import apply_device_message

        org_id = topic.split('/')[0]
        if apply_device_message(device, org_id, text, publish=publish):
            return OUTCOME_ENROLLMENT

    _store(topic, text, device)
    logger.info('Kept a device message for decoding: topic=%s device=%s', topic, device.code if device else mac or '?')
    return OUTCOME_STORED

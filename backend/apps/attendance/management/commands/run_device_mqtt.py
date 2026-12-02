"""
Management command: run_device_mqtt

Long-running listener for biometric devices that speak MQTT. Connects to the broker in DEVICE_MQTT_HOST (our own
Mosquitto; see deploy/mosquitto/README.md), subscribes to every topic, and hands each message to
`services_device_mqtt.handle_message`. Reconnects on its own if the broker restarts. Run it under the process manager
next to the Celery worker:

    python manage.py run_device_mqtt
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

logger = logging.getLogger(__name__)

SUBSCRIBE_TOPIC = '#'
CLIENT_ID = 'hrms-device-listener'


class Command(BaseCommand):
    help = 'Listen to the biometric devices on the MQTT broker and record their heartbeats and messages.'

    def handle(self, *args, **options):
        import paho.mqtt.client as mqtt

        if not settings.DEVICE_MQTT_HOST:
            raise CommandError('DEVICE_MQTT_HOST is not set; the device listener is disabled.')

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=CLIENT_ID, clean_session=True)
        if settings.DEVICE_MQTT_USERNAME:
            client.username_pw_set(settings.DEVICE_MQTT_USERNAME, settings.DEVICE_MQTT_PASSWORD or None)
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        client.reconnect_delay_set(min_delay=1, max_delay=60)

        self.stdout.write(f'Connecting to {settings.DEVICE_MQTT_HOST}:{settings.DEVICE_MQTT_PORT} ...')
        client.connect(settings.DEVICE_MQTT_HOST, settings.DEVICE_MQTT_PORT, keepalive=60)
        try:
            client.loop_forever(retry_first_connection=True)
        except KeyboardInterrupt:
            client.disconnect()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            logger.error('Device broker refused the connection: %s', reason_code)
            return
        client.subscribe(SUBSCRIBE_TOPIC, qos=1)
        logger.info('Connected to the device broker; listening on %s', SUBSCRIBE_TOPIC)
        self.stdout.write(self.style.SUCCESS('Connected; listening to devices.'))

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        logger.warning('Disconnected from the device broker (%s); reconnecting', reason_code)

    def _on_message(self, client, userdata, message):
        import json

        from apps.attendance.services_device_mqtt import handle_message

        # Lets an active enrolment send the device its next command over this same connection.
        def publish(topic, payload):
            client.publish(topic, json.dumps(payload), qos=1)

        # The listener lives for days: drop database connections that timed out before using one.
        close_old_connections()
        try:
            handle_message(message.topic, message.payload, publish=publish)
        except Exception:  # one bad message must never stop the listener
            logger.exception('Could not process a device message on topic %s', message.topic)

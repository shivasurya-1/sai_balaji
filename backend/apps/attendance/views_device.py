"""
Phase 6B Task E.3 — device punch push endpoint. Authenticated by the
device's own `api_key` (a bearer-style header), not by a logged-in user
session — a device has no user account. This is the documented
simplification versus a full Phase 4 scoped API-key object (see
PHASE6B_REPORT.md).
"""
from __future__ import annotations

from datetime import datetime
import hmac

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.responses import error, success


class DevicePunchPushView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        from apps.attendance.models_device import AttendanceDevice

        api_key = request.headers.get('X-Device-Api-Key', '')
        device = AttendanceDevice.objects.filter(api_key=api_key, is_active=True).first() if api_key else None
        if device is None:
            return error('Invalid or missing device API key.', http_status=status.HTTP_401_UNAUTHORIZED)

        rows = request.data.get('punches')
        if not isinstance(rows, list) or not rows:
            return error('punches must be a non-empty list.', http_status=status.HTTP_400_BAD_REQUEST)
        if len(rows) > 500:
            return error('At most 500 punches may be sent per request.', http_status=status.HTTP_400_BAD_REQUEST)

        parsed_rows = []
        for i, row in enumerate(rows):
            missing = [f for f in ('device_punch_id', 'employee_code', 'punch_type', 'device_time') if not row.get(f)]
            if missing:
                return error(f'Row {i}: missing field(s) {missing}.', http_status=status.HTTP_400_BAD_REQUEST)
            if row['punch_type'] not in ('IN', 'OUT'):
                return error(f"Row {i}: punch_type must be IN or OUT.", http_status=status.HTTP_400_BAD_REQUEST)
            try:
                device_time = datetime.fromisoformat(row['device_time'])
            except ValueError:
                return error(f'Row {i}: device_time must be ISO-8601.', http_status=status.HTTP_400_BAD_REQUEST)
            parsed_rows.append({**row, 'device_time': device_time})

        from apps.attendance.services_device_push import push_punches
        results = push_punches(device, parsed_rows)
        return success('Punches processed.', data={'results': [r.as_dict() for r in results]})


class PetpoojaPunchIngestView(APIView):
    """Receives punches the biometric devices POST over HTTPS to /push_punch_data (their own JSON shape, not ours).

    The device is identified by the MAC inside each record; the firmware's fixed `access_token` header is checked only
    when DEVICE_PUNCH_ACCESS_TOKEN is configured. Always answers 200 with a short JSON body so the device marks the
    punch as sent and does not keep retrying."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        from django.conf import settings

        expected = settings.DEVICE_PUNCH_ACCESS_TOKEN
        provided = request.headers.get('access_token', '')
        if expected and not hmac.compare_digest(provided, expected):
            return Response({'status': False, 'message': 'unauthorized'}, status=status.HTTP_401_UNAUTHORIZED)

        records = request.data
        if not isinstance(records, list):
            return Response({'status': False, 'message': 'expected a list'}, status=status.HTTP_400_BAD_REQUEST)

        from apps.attendance.services_device_http import ingest_punch_records
        result = ingest_punch_records(records)
        return Response({'status': True, 'message': 'success', 'summary': result.as_dict()})

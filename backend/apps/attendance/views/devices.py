"""Settings → Biometric Devices: register devices against a branch or a project site, and track thumb registrations.

Read access needs settings.view; changes need settings.edit (HasSettingsPermission). A device is never deleted, only
switched off (is_active=False), so its punch history stays intact.
"""
from __future__ import annotations

import logging

from django.db import IntegrityError
from rest_framework import status
from rest_framework.views import APIView

from core.pagination import paginate, paginated_data
from core.permissions import HasSettingsPermission
from core.responses import error, first_error, success

from apps.attendance.models_device import AttendanceDevice
from apps.attendance.models_device_enrollment import DeviceEnrollment
from apps.attendance.serializers_device import (
    DeviceSerializer,
    DeviceWriteSerializer,
    EnrollmentCreateSerializer,
    EnrollmentSerializer,
)
from apps.attendance.services_device_admin import (
    DeviceAdminError,
    add_enrollment,
    devices_with_counts,
    remove_enrollment,
    save_device,
    unregistered_devices,
)

logger = logging.getLogger(__name__)

_NOT_FOUND = 'Device not found.'


def _filtered_devices(params):
    qs = devices_with_counts()
    for param, field in (('branch', 'branch_id'), ('project', 'project_id'), ('protocol', 'protocol')):
        if params.get(param):
            qs = qs.filter(**{field: params[param]})
    if params.get('is_active') in ('true', 'false'):
        qs = qs.filter(is_active=params['is_active'] == 'true')
    search = (params.get('search') or '').strip()
    if search:
        from django.db.models import Q
        qs = qs.filter(Q(code__icontains=search) | Q(name__icontains=search) | Q(mac_address__icontains=search))
    return qs.order_by('code')


class DeviceListCreateView(APIView):
    permission_classes = [HasSettingsPermission]

    def get(self, request):
        page_obj, paginator = paginate(_filtered_devices(request.query_params), request)
        results = DeviceSerializer(page_obj, many=True).data
        return success('Devices retrieved.', data=paginated_data(paginator, page_obj, results))

    def post(self, request):
        serializer = DeviceWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors, http_status=status.HTTP_400_BAD_REQUEST)
        device = save_device(request.user, serializer.validated_data)
        data = DeviceSerializer(devices_with_counts().get(pk=device.pk)).data
        if device.protocol == AttendanceDevice.PROTOCOL_HTTP_PUSH:
            data['api_key'] = device.api_key  # shown once, at creation, for the site connector's configuration
        return success('Device added.', data=data, http_status=status.HTTP_201_CREATED)


class DeviceDetailView(APIView):
    permission_classes = [HasSettingsPermission]

    def get(self, request, pk):
        device = devices_with_counts().filter(pk=pk).first()
        if device is None:
            return error(_NOT_FOUND, http_status=status.HTTP_404_NOT_FOUND)
        return success('Device retrieved.', data=DeviceSerializer(device).data)

    def patch(self, request, pk):
        device = AttendanceDevice.objects.filter(pk=pk).first()
        if device is None:
            return error(_NOT_FOUND, http_status=status.HTTP_404_NOT_FOUND)
        serializer = DeviceWriteSerializer(device, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors, http_status=status.HTTP_400_BAD_REQUEST)
        save_device(request.user, serializer.validated_data, device)
        return success('Device updated.', data=DeviceSerializer(devices_with_counts().get(pk=pk)).data)


class DeviceEnrollmentListCreateView(APIView):
    permission_classes = [HasSettingsPermission]

    def get(self, request, pk):
        if not AttendanceDevice.objects.filter(pk=pk).exists():
            return error(_NOT_FOUND, http_status=status.HTTP_404_NOT_FOUND)
        qs = DeviceEnrollment.objects.select_related('employee').filter(device_id=pk)
        if request.query_params.get('status'):
            qs = qs.filter(status=request.query_params['status'])
        page_obj, paginator = paginate(qs.order_by('device_user_id'), request)
        results = EnrollmentSerializer(page_obj, many=True).data
        return success('Registrations retrieved.', data=paginated_data(paginator, page_obj, results))

    def post(self, request, pk):
        device = AttendanceDevice.objects.select_related('project').filter(pk=pk, is_active=True).first()
        if device is None:
            return error('Device not found or switched off.', http_status=status.HTTP_404_NOT_FOUND)
        serializer = EnrollmentCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors, http_status=status.HTTP_400_BAD_REQUEST)
        values = serializer.validated_data
        try:
            enrollment = add_enrollment(
                request.user, device, values['employee'], values.get('device_user_id', ''), values['status'], values['note'],
            )
        except DeviceAdminError as exc:
            return error(str(exc), http_status=status.HTTP_400_BAD_REQUEST)
        return success('Registration recorded.', data=EnrollmentSerializer(enrollment).data, http_status=status.HTTP_201_CREATED)


class DeviceEnrollmentRemoveView(APIView):
    permission_classes = [HasSettingsPermission]

    def post(self, request, pk, enrollment_pk):
        enrollment = (
            DeviceEnrollment.objects.select_related('employee', 'device').filter(pk=enrollment_pk, device_id=pk).first()
        )
        if enrollment is None:
            return error('Registration not found.', http_status=status.HTTP_404_NOT_FOUND)
        try:
            remove_enrollment(request.user, enrollment)
        except DeviceAdminError as exc:
            return error(str(exc), http_status=status.HTTP_400_BAD_REQUEST)
        message = 'Registration removed.'
        if not _delete_from_device(enrollment):
            message = (f'Registration removed here, but the device could not be told. '
                       f'Delete ID {enrollment.device_user_id} on the device itself.')
        return success(message, data=EnrollmentSerializer(enrollment).data)


def _delete_from_device(enrollment) -> bool:
    """Send the device command 65534 for this registration's ID (MQTT devices only). False if it could not be sent; the
    removal here stands either way."""
    from apps.attendance.services_device_enroll import EnrollError, start_device_removal
    from apps.attendance.services_device_mqtt import publish_to_broker

    device = enrollment.device
    if device.protocol != AttendanceDevice.PROTOCOL_MQTT:
        return True
    try:
        start_device_removal(device, enrollment, lambda topic, payload: publish_to_broker([(topic, payload)]))
    except EnrollError as exc:
        logger.warning('Did not delete ID %s from device %s: %s', enrollment.device_user_id, device.code, exc)
        return False
    except Exception:
        logger.exception('Could not reach the device broker to delete ID %s from %s', enrollment.device_user_id, device.code)
        return False
    return True


class DeviceEnrollmentStartView(APIView):
    """Start a live fingerprint registration on the device: the device beeps and the person presses their thumb, and the
    status moves from pending to enrolled (or failed) on its own as the device reports back. Poll the enrolment to show
    progress. Cancel with the same URL and DELETE."""
    permission_classes = [HasSettingsPermission]

    def _get(self, pk, enrollment_pk):
        return (
            DeviceEnrollment.objects.select_related('device', 'employee')
            .filter(pk=enrollment_pk, device_id=pk).first()
        )

    def post(self, request, pk, enrollment_pk):
        from apps.attendance.models_device_enrollment import DeviceEnrollment as DE
        from apps.attendance.services_device_enroll import EnrollError, start_enrollment
        from apps.attendance.services_device_mqtt import publish_to_broker

        enrollment = self._get(pk, enrollment_pk)
        if enrollment is None:
            return error('Registration not found.', http_status=status.HTTP_404_NOT_FOUND)
        if enrollment.status not in (DE.STATUS_PENDING, DE.STATUS_FAILED):
            return error('This registration is not waiting to be started.', http_status=status.HTTP_400_BAD_REQUEST)
        # A failed registration is tried again under the same device number, so no number is wasted.
        enrollment.status = DE.STATUS_PENDING
        enrollment.fingers_done = 0
        enrollment.progress_message = 'Starting…'
        try:
            enrollment.save(update_fields=['status', 'fingers_done', 'progress_message', 'updated_at'])
        except IntegrityError:
            return error('This person, or this device ID, has since been registered on this device by another entry.',
                         http_status=status.HTTP_400_BAD_REQUEST)
        try:
            start_enrollment(enrollment.device, enrollment, lambda topic, payload: publish_to_broker([(topic, payload)]))
        except EnrollError as exc:
            return error(str(exc), http_status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            logger.exception('Could not reach the device broker to start enrolment')
            return error('Could not reach the device. Check it is online and try again.',
                         http_status=status.HTTP_502_BAD_GATEWAY)
        return success('Registration started; ask the person to press their thumb on the device.',
                       data=EnrollmentSerializer(enrollment).data)

    def delete(self, request, pk, enrollment_pk):
        from apps.attendance.services_device_enroll import cancel_enrollment
        from apps.attendance.services_device_mqtt import publish_to_broker

        enrollment = self._get(pk, enrollment_pk)
        if enrollment is None:
            return error('Registration not found.', http_status=status.HTTP_404_NOT_FOUND)
        try:
            cancel_enrollment(enrollment.device, lambda topic, payload: publish_to_broker([(topic, payload)]))
        except Exception:
            logger.exception('Could not tell the device to cancel enrolment')
        # No longer running: device replies (including the COMMAND_LEAVE_ENROLL this causes) must not advance it, and
        # it can be started again from the list.
        enrollment.phase = ''
        fields = ['phase', 'updated_at']
        if enrollment.status == enrollment.STATUS_PENDING:
            enrollment.fingers_done = 0
            enrollment.scans_done = 0
            enrollment.progress_message = ''
            fields += ['fingers_done', 'scans_done', 'progress_message']
        enrollment.save(update_fields=fields)
        return success('Registration cancelled on the device.', data=EnrollmentSerializer(enrollment).data)


class UnregisteredDeviceListView(APIView):
    """Devices that are talking to our broker but are not registered here, so an admin can add them."""
    permission_classes = [HasSettingsPermission]

    def get(self, request):
        return success('Unregistered devices retrieved.', data={'results': unregistered_devices()})

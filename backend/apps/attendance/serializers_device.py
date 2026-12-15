"""Serializers for managing biometric devices and their thumb enrolments (Settings → Biometric Devices)."""
from __future__ import annotations

from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.attendance.models_device import AttendanceDevice, normalise_mac
from apps.attendance.models_device_enrollment import DeviceEnrollment

# A device that has not been heard from for this long is shown as offline (heartbeats come every ~15 s).
ONLINE_WINDOW = timedelta(minutes=3)


class DeviceSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source='branch.branch_name', read_only=True, default='')
    project_name = serializers.CharField(source='project.name', read_only=True, default='')
    project_code = serializers.CharField(source='project.code', read_only=True, default='')
    is_online = serializers.SerializerMethodField()
    enrolled_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = AttendanceDevice
        fields = [
            'id', 'code', 'name', 'type', 'protocol', 'branch', 'branch_name', 'project', 'project_code', 'project_name',
            'mac_address', 'mac_reported', 'firmware_version', 'serial', 'is_active', 'last_seen_at', 'is_online', 'enrolled_count',
            'created_at', 'updated_at',
        ]

    def get_is_online(self, device) -> bool:
        return bool(device.is_active and device.last_seen_at and timezone.now() - device.last_seen_at <= ONLINE_WINDOW)


class DeviceWriteSerializer(serializers.ModelSerializer):
    """Create / edit a device. A project-site device takes its branch from the project."""

    class Meta:
        model = AttendanceDevice
        fields = ['code', 'name', 'type', 'protocol', 'branch', 'project', 'mac_address', 'serial', 'is_active']
        extra_kwargs = {'mac_address': {'required': False, 'allow_null': True, 'allow_blank': True}}

    def validate_code(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Device code is required.')
        return value

    def validate_mac_address(self, value):
        if not value:
            return None
        mac = normalise_mac(value)
        if not mac:
            raise serializers.ValidationError('Enter the MAC address as six pairs, e.g. 78:1C:3C:B6:09:C2.')
        clash = AttendanceDevice.objects.filter(mac_address=mac)
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError('Another device already has this MAC address.')
        return mac

    def validate(self, attrs):
        def current(field):
            if field in attrs:
                return attrs[field]
            return getattr(self.instance, field, None) if self.instance is not None else None

        project, branch = current('project'), current('branch')
        if project is not None:
            if 'branch' in attrs and branch is not None and branch.pk != project.branch_id:
                raise serializers.ValidationError({'branch': f'Project {project.code} belongs to another branch.'})
            attrs['branch'] = project.branch
        elif branch is None:
            raise serializers.ValidationError({'branch': 'Choose the branch (or the project site) this device serves.'})

        if self.instance is not None and 'mac_address' in attrs and attrs['mac_address'] != self.instance.mac_address:
            attrs['mac_reported'] = ''  # a different device now: wait for its own heartbeat before addressing it

        protocol = current('protocol') or AttendanceDevice.PROTOCOL_HTTP_PUSH
        if protocol == AttendanceDevice.PROTOCOL_MQTT and not current('mac_address'):
            raise serializers.ValidationError({'mac_address': 'An MQTT device is recognised by its MAC address; enter it.'})
        return attrs


class EnrollmentSerializer(serializers.ModelSerializer):
    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)

    class Meta:
        model = DeviceEnrollment
        fields = [
            'id', 'device', 'employee', 'employee_code', 'employee_name', 'device_user_id', 'status',
            'phase', 'fingers_done', 'progress_message', 'enrolled_at', 'removed_at', 'note', 'created_at', 'updated_at',
        ]


class EnrollmentCreateSerializer(serializers.Serializer):
    """Record a thumb registration for an employee on a device. `device_user_id` (a number) defaults to the next free number on the device.
    `status` is 'pending' (to be registered) or 'enrolled' (already registered on the device)."""
    employee = serializers.UUIDField()
    device_user_id = serializers.CharField(max_length=50, required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=[DeviceEnrollment.STATUS_PENDING, DeviceEnrollment.STATUS_ENROLLED], default=DeviceEnrollment.STATUS_PENDING,
    )
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')

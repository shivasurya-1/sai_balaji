"""CRUD API for the master Designation list (requirements 3.1)."""
import logging
import re

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog
from apps.accounts.models_org_masters import Designation
from apps.accounts.services_placement import resync_designation_holders
from core.permissions import has_perm as _has_perm
from core.responses import error, first_error, get_client_ip, success

logger = logging.getLogger(__name__)


def _slug_code(name: str) -> str:
    cleaned = re.sub(r'[^A-Za-z0-9]+', '_', (name or '').strip().upper()).strip('_')
    return (cleaned or 'DESIG')[:50]


class DesignationSerializer(serializers.ModelSerializer):
    code = serializers.CharField(max_length=50, required=False, allow_blank=True)

    class Meta:
        model = Designation
        fields = ['id', 'code', 'name', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_name(self, value):
        name = (value or '').strip()
        if not name:
            raise serializers.ValidationError('Designation name is required.')
        return name

    def validate(self, attrs):
        raw_code = (attrs.get('code') or '').strip().upper()
        if not raw_code and self.instance is None:
            raw_code = _slug_code(attrs.get('name', ''))
        if raw_code:
            qs = Designation.objects.filter(code__iexact=raw_code)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({'code': f'Designation code "{raw_code}" already exists.'})
            attrs['code'] = raw_code
        return attrs


class DesignationListCreateView(APIView):
    """GET/POST /api/org-structure/designations/ — master list of designations."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not (_has_perm(request.user, 'org_chart.view') or _has_perm(request.user, 'employees.view')):
            return error('You do not have permission to view designations.', http_status=status.HTTP_403_FORBIDDEN)
        qs = Designation.objects.all()
        if request.query_params.get('active') == 'true':
            qs = qs.filter(is_active=True)
        return success('Designations retrieved.', data=DesignationSerializer(qs, many=True).data)

    def post(self, request):
        if not (_has_perm(request.user, 'org_structure.create') or _has_perm(request.user, 'settings.edit')):
            return error('You do not have permission to create designations.', http_status=status.HTTP_403_FORBIDDEN)
        serializer = DesignationSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        instance = serializer.save()
        AuditLog.objects.create(
            user=request.user, action='designation_created', module='org_structure',
            object_id=str(instance.pk), changes={'code': instance.code, 'name': instance.name},
            ip_address=get_client_ip(request),
        )
        return success('Designation created.', data=DesignationSerializer(instance).data, http_status=status.HTTP_201_CREATED)


class DesignationDetailView(APIView):
    """PUT/PATCH/DELETE /api/org-structure/designations/<pk>/."""

    permission_classes = [IsAuthenticated]

    def _get(self, pk):
        return Designation.objects.filter(pk=pk).first()

    def put(self, request, pk):
        if not (_has_perm(request.user, 'org_structure.edit') or _has_perm(request.user, 'settings.edit')):
            return error('You do not have permission to edit designations.', http_status=status.HTTP_403_FORBIDDEN)
        instance = self._get(pk)
        if instance is None:
            return error('Designation not found.', http_status=status.HTTP_404_NOT_FOUND)
        serializer = DesignationSerializer(instance, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        old_name = instance.name
        updated = serializer.save()
        if updated.name != old_name:
            # Employees take their designation text from their seat, so a rename must reach them too.
            resync_designation_holders(updated)
        AuditLog.objects.create(
            user=request.user, action='designation_updated', module='org_structure',
            object_id=str(updated.pk), changes={'code': updated.code, 'name': updated.name, 'is_active': updated.is_active},
            ip_address=get_client_ip(request),
        )
        return success('Designation updated.', data=DesignationSerializer(updated).data)

    def patch(self, request, pk):
        return self.put(request, pk)

    def delete(self, request, pk):
        if not (_has_perm(request.user, 'org_structure.delete') or _has_perm(request.user, 'settings.edit')):
            return error('You do not have permission to deactivate designations.', http_status=status.HTTP_403_FORBIDDEN)
        instance = self._get(pk)
        if instance is None:
            return error('Designation not found.', http_status=status.HTTP_404_NOT_FOUND)
        instance.is_active = False
        instance.save(update_fields=['is_active', 'updated_at'])
        AuditLog.objects.create(
            user=request.user, action='designation_deactivated', module='org_structure',
            object_id=str(instance.pk), changes={'name': instance.name},
            ip_address=get_client_ip(request),
        )
        return success('Designation deactivated.', data=DesignationSerializer(instance).data)

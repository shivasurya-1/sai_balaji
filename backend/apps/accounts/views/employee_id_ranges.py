"""Settings → Employee ID Ranges: list, add, edit, deactivate and delete the numeric employee-ID ranges
(EmployeeCodeSeries). A type may have several ranges; see that model's docstring for how IDs are issued."""
import logging

from django.db import transaction
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, EmployeeCodeSeries, User
from apps.accounts.serializers import EmployeeCodeSeriesSerializer
from apps.accounts.views.shared import CanManageRoles
from core.responses import error, get_client_ip, success

logger = logging.getLogger(__name__)


def _audit(request, action: str, series: EmployeeCodeSeries, changes: dict) -> None:
    AuditLog.objects.create(
        user=request.user, action=action, module='accounts', object_id=series.employment_type,
        changes={'range_id': series.pk, **{key: str(value) for key, value in changes.items()}},
        ip_address=get_client_ip(request),
    )


class EmployeeCodeSeriesListView(APIView):
    """GET /settings/employee-code/series/ — every range, grouped by type in the
    response order. A type with no range at all gets its built-in default on
    first read (same seeding generate_employee_id_for_type does), so a type
    added after this feature shipped still shows up without a migration.
    POST adds a range."""
    permission_classes = [IsAuthenticated, CanManageRoles]

    def get(self, request):
        existing = set(EmployeeCodeSeries.objects.values_list('employment_type', flat=True))
        for value, _label in User.EMPLOYMENT_TYPE_CHOICES:
            if value not in existing:
                EmployeeCodeSeries.ensure_default_for_type(value)
        series = EmployeeCodeSeries.objects.all().order_by('employment_type', 'range_start')
        return success('Employee code series retrieved.', data=EmployeeCodeSeriesSerializer(series, many=True).data)

    @transaction.atomic
    def post(self, request):
        serializer = EmployeeCodeSeriesSerializer(data=request.data)
        if not serializer.is_valid():
            return error('Please fix the errors below.', data=serializer.errors)
        series = serializer.save()
        _audit(request, 'employee_code_series_created', series, serializer.validated_data)
        logger.info('Employee ID range %s added for %s by user %s', series.pk, series.employment_type, request.user.pk)
        return success('Employee ID range added.', data=EmployeeCodeSeriesSerializer(series).data, http_status=status.HTTP_201_CREATED)


class EmployeeCodeSeriesDetailView(APIView):
    """/settings/employee-code/series/<key>/ — `key` is the range's id, or (the
    older form, still accepted) an employment type, meaning that type's first
    range. PUT/PATCH edit it; DELETE removes a range that never issued an ID."""
    permission_classes = [IsAuthenticated, CanManageRoles]

    @staticmethod
    def _find(key: str, lock: bool = False):
        rows = EmployeeCodeSeries.objects.select_for_update() if lock else EmployeeCodeSeries.objects.all()
        if key.isdigit():
            return rows.filter(pk=int(key)).first()
        if key not in dict(User.EMPLOYMENT_TYPE_CHOICES):
            return None
        first = EmployeeCodeSeries.ensure_default_for_type(key)
        return rows.filter(pk=first.pk).first()

    @transaction.atomic
    def put(self, request, key: str):
        series = self._find(key, lock=True)
        if series is None:
            return error('Employee ID range not found.', http_status=status.HTTP_404_NOT_FOUND)
        serializer = EmployeeCodeSeriesSerializer(series, data=request.data, partial=True)
        if not serializer.is_valid():
            return error('Please fix the errors below.', data=serializer.errors)
        serializer.save()
        _audit(request, 'employee_code_series_updated', series, serializer.validated_data)
        logger.info('Employee ID range %s (%s) updated by user %s', series.pk, series.employment_type, request.user.pk)
        return success('Employee code series updated.', data=serializer.data)

    def patch(self, request, key: str):
        return self.put(request, key)

    @transaction.atomic
    def delete(self, request, key: str):
        series = self._find(key, lock=True)
        if series is None:
            return error('Employee ID range not found.', http_status=status.HTTP_404_NOT_FOUND)
        if EmployeeCodeSeriesSerializer().get_has_issued_ids(series):
            return error('This range has already issued employee IDs, so it cannot be deleted. Deactivate it instead.')
        if not EmployeeCodeSeries.objects.filter(employment_type=series.employment_type).exclude(pk=series.pk).exists():
            return error(f'{series.employment_type} needs at least one ID range. Edit this one, or add another before deleting it.')
        _audit(request, 'employee_code_series_deleted', series, {'range_start': series.range_start, 'range_end': series.range_end})
        logger.info('Employee ID range %s (%s) deleted by user %s', series.pk, series.employment_type, request.user.pk)
        series.delete()
        return success('Employee ID range deleted.')

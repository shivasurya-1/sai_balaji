"""Settings > Employee ID: the company's ID format (EmployeeIdScheme) and a preview of the next IDs.

GET  /settings/employee-id-format/  the format, every employment type with its category, and the next ID per category
PUT  /settings/employee-id-format/  change it (settings.edit). Only IDs issued afterwards follow the new format."""
import logging
import re

from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, User
from apps.accounts.models_employee_id import CATEGORY_CHOICES, EmployeeIdScheme
from apps.accounts.services_employee_id import preview_employee_id
from apps.accounts.views.shared import CanManageRoles
from core.responses import error, first_error, get_client_ip, success

logger = logging.getLogger(__name__)

_LETTERS_RE = re.compile(r'^[A-Z]{1,3}$')
_TEMP_PREFIX_RE = re.compile(r'^[A-Z]{1,3}[-/]?$')


class EmployeeIdSchemeSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployeeIdScheme
        fields = ['employee_letter', 'worker_letter', 'temporary_prefix', 'sequence_digits', 'temporary_digits', 'type_categories']

    def validate_employee_letter(self, value: str) -> str:
        return self._letters(value)

    def validate_worker_letter(self, value: str) -> str:
        return self._letters(value)

    def validate_temporary_prefix(self, value: str) -> str:
        value = (value or '').strip().upper()
        if not _TEMP_PREFIX_RE.match(value):
            raise serializers.ValidationError('Use 1 to 3 letters, optionally followed by - or /, for example E-.')
        return value

    def validate_sequence_digits(self, value: int) -> int:
        return self._digits(value)

    def validate_temporary_digits(self, value: int) -> int:
        return self._digits(value)

    def validate_type_categories(self, value: dict) -> dict:
        types = {choice for choice, _label in User.EMPLOYMENT_TYPE_CHOICES}
        categories = dict(CATEGORY_CHOICES)
        if not isinstance(value, dict) or any(key not in types or item not in categories for key, item in value.items()):
            raise serializers.ValidationError('Each employment type must be Employee, Worker or Temporary.')
        return value

    def validate(self, attrs: dict) -> dict:
        employee = attrs.get('employee_letter', getattr(self.instance, 'employee_letter', 'E'))
        worker = attrs.get('worker_letter', getattr(self.instance, 'worker_letter', 'W'))
        temporary = attrs.get('temporary_prefix', getattr(self.instance, 'temporary_prefix', 'E-'))
        if employee == worker:
            raise serializers.ValidationError({'worker_letter': 'Workers need a different letter from employees.'})
        if temporary in (employee, worker):
            raise serializers.ValidationError({'temporary_prefix': 'Add a - (or use other letters) so temporary IDs differ from the others.'})
        return attrs

    @staticmethod
    def _letters(value: str) -> str:
        value = (value or '').strip().upper()
        if not _LETTERS_RE.match(value):
            raise serializers.ValidationError('Use 1 to 3 letters, for example E.')
        return value

    @staticmethod
    def _digits(value: int) -> int:
        if not 2 <= value <= 6:
            raise serializers.ValidationError('Use 2 to 6 digits.')
        return value


def _payload(scheme: EmployeeIdScheme) -> dict:
    today = timezone.localdate()
    types = [{'value': value, 'label': label, 'category': scheme.category_for(value)} for value, label in User.EMPLOYMENT_TYPE_CHOICES]
    first_of = {category: next((row['value'] for row in types if row['category'] == category), None) for category, _l in CATEGORY_CHOICES}
    return {
        **EmployeeIdSchemeSerializer(scheme).data,
        'employment_types': types,
        'categories': [{'value': value, 'label': label} for value, label in CATEGORY_CHOICES],
        # The next ID each category would get for someone joining today (None when no employment type uses it).
        'next_ids': {category: preview_employee_id(type_value, today) if type_value else None for category, type_value in first_of.items()},
        'updated_at': scheme.updated_at,
    }


class EmployeeIdSchemeView(APIView):
    permission_classes = [IsAuthenticated, CanManageRoles]

    def get(self, request):
        return success('Employee ID format retrieved.', data=_payload(EmployeeIdScheme.current()))

    def put(self, request):
        scheme = EmployeeIdScheme.current()
        before = EmployeeIdSchemeSerializer(scheme).data
        serializer = EmployeeIdSchemeSerializer(scheme, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        scheme = serializer.save(updated_by=request.user)
        after = EmployeeIdSchemeSerializer(scheme).data
        changes = {key: {'from': before[key], 'to': after[key]} for key in after if before[key] != after[key]}
        if changes:
            AuditLog.objects.create(user=request.user, action='employee_id_format_changed', module='accounts',
                                    object_id=str(scheme.pk), changes=changes, ip_address=get_client_ip(request))
            logger.info('Employee ID format changed by user %s: %s', request.user.pk, ', '.join(changes))
        return success('Employee ID format saved. New IDs follow it; existing IDs are not changed.', data=_payload(scheme))

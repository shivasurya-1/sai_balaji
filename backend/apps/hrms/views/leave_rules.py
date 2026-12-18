"""GET/PUT /api/leave/rules/ — the company leave and attendance rules (LeaveRuleSettings) Head Office HR maintains."""
import logging

from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog
from apps.hrms.models_leave_rules import LeaveRuleSettings
from core.permissions import has_perm
from core.responses import error, first_error, get_client_ip, success

logger = logging.getLogger(__name__)


class LeaveRuleSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveRuleSettings
        fields = ['probation_days', 'emergency_leave_max_per_month', 'extra_cl_enabled', 'extra_cl_base_days', 'extra_cl_slabs',
                  'leave_year_start_month', 'sunday_full_day_enabled', 'sunday_full_day_start', 'sunday_full_day_end',
                  'biometric_retention_days', 'auto_confirm_after_probation', 'worker_leave_unpaid', 'updated_at']
        read_only_fields = ['updated_at']

    def validate_leave_year_start_month(self, value):
        if not 1 <= value <= 12:
            raise serializers.ValidationError('Choose a month from 1 (January) to 12 (December).')
        return value

    def validate_probation_days(self, value):
        if value > 730:
            raise serializers.ValidationError('Probation cannot be longer than 730 days.')
        return value

    def validate_extra_cl_slabs(self, value):
        if not isinstance(value, list) or len(value) > 10:
            raise serializers.ValidationError('Give up to 10 slabs.')
        cleaned = []
        for slab in value:
            try:
                low, high, days = int(slab['min_present']), int(slab['max_present']), float(slab['days'])
            except (KeyError, TypeError, ValueError):
                raise serializers.ValidationError('Each slab needs min_present, max_present and days.')
            if low < 0 or high < low or days < 0 or days > 5 or (days * 2) != int(days * 2):
                raise serializers.ValidationError('Each slab needs 0 <= from <= to, and 0 to 5 days in steps of half a day.')
            cleaned.append({'min_present': low, 'max_present': high, 'days': days})
        cleaned.sort(key=lambda slab: slab['min_present'])
        for earlier, later in zip(cleaned, cleaned[1:]):
            if later['min_present'] <= earlier['max_present']:
                raise serializers.ValidationError('Slabs must not overlap.')
        return cleaned

    def validate(self, attrs):
        start = attrs.get('sunday_full_day_start', getattr(self.instance, 'sunday_full_day_start', None))
        end = attrs.get('sunday_full_day_end', getattr(self.instance, 'sunday_full_day_end', None))
        if start and end and end <= start:
            raise serializers.ValidationError('The Sunday window must end after it starts.')
        return attrs


def _can_manage(user) -> bool:
    return has_perm(user, 'leave_rules.manage') or has_perm(user, 'settings.edit')


class LeaveRuleSettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        data = LeaveRuleSettingsSerializer(LeaveRuleSettings.current()).data
        data['can_edit'] = _can_manage(request.user)
        return success('Leave rules.', data)

    def put(self, request):
        if not _can_manage(request.user):
            return error('Only Head Office HR can change the leave rules.', http_status=403)
        row = LeaveRuleSettings.current()
        before = LeaveRuleSettingsSerializer(row).data
        serializer = LeaveRuleSettingsSerializer(row, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        serializer.save()
        after = LeaveRuleSettingsSerializer(row).data
        AuditLog.objects.create(user=request.user, action='leave_rules_updated', module='settings', object_id=str(row.pk),
                                changes={'before': {k: str(v) for k, v in before.items()}, 'after': {k: str(v) for k, v in after.items()}},
                                ip_address=get_client_ip(request))
        logger.info('Leave rules updated by %s', request.user.pk)
        return success('Leave rules saved.', {**after, 'can_edit': True})

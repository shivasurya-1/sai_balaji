"""Serializers for Settings > Approval rules > Groups (models_approval_groups.py)."""
from __future__ import annotations

from rest_framework import serializers

from apps.accounts.models import OrgUnit, PermissionTemplate, Position, User
from apps.accounts.models_approval_groups import WORKFLOW_CHOICES, ApprovalGroup, ApprovalGroupLevel
from apps.branch.models import Branch
from apps.hrms.models_project import Project

MAX_APPROVING_LEVELS = 2
MAX_LEVEL = 3


class ApprovalGroupLevelSerializer(serializers.ModelSerializer):
    approver_user = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(is_active=True), required=False, allow_null=True)
    approver_position = serializers.PrimaryKeyRelatedField(queryset=Position.objects.filter(is_active=True), required=False, allow_null=True)
    approver_template = serializers.PrimaryKeyRelatedField(queryset=PermissionTemplate.objects.all(), required=False, allow_null=True)
    level = serializers.IntegerField(min_value=1, max_value=MAX_LEVEL)

    class Meta:
        model = ApprovalGroupLevel
        fields = ['level', 'approver_kind', 'approver_user', 'approver_position', 'approver_template', 'is_inform_only']

    def validate(self, attrs):
        kind = attrs['approver_kind']
        needs = {
            ApprovalGroupLevel.KIND_PERSON: ('approver_user', 'Choose the person for this level.'),
            ApprovalGroupLevel.KIND_SEAT: ('approver_position', 'Choose the seat for this level.'),
            ApprovalGroupLevel.KIND_ROLE_ANY: ('approver_template', 'Choose the role for this level.'),
            ApprovalGroupLevel.KIND_ROLE_BRANCH: ('approver_template', 'Choose the role for this level.'),
        }
        wanted = needs.get(kind)
        if wanted and not attrs.get(wanted[0]):
            raise serializers.ValidationError(wanted[1])
        # Keep only the reference the kind uses, so a stale choice never lingers on the row.
        for name in ('approver_user', 'approver_position', 'approver_template'):
            if not wanted or wanted[0] != name:
                attrs[name] = None
        return attrs


class ApprovalGroupLevelsSerializer(serializers.Serializer):
    """All levels of one group for one workflow, replaced together."""
    workflow_type = serializers.ChoiceField(choices=WORKFLOW_CHOICES)
    levels = ApprovalGroupLevelSerializer(many=True)

    def validate_levels(self, levels):
        numbers = [row['level'] for row in levels]
        if len(numbers) != len(set(numbers)):
            raise serializers.ValidationError('Each level number can be used once.')
        approving = [row for row in levels if not row.get('is_inform_only')]
        auto = [row for row in approving if row['approver_kind'] == ApprovalGroupLevel.KIND_AUTO_APPROVE]
        if auto and len(approving) > 1:
            raise serializers.ValidationError('"No approval" must be the only approving level; other levels can only be inform-only.')
        if auto and self.initial_data.get('workflow_type') != 'leave':
            raise serializers.ValidationError('"No approval" is available for leave only.')
        if levels and not approving:
            raise serializers.ValidationError('At least one level must approve; inform-only levels never decide a request.')
        if len(approving) > MAX_APPROVING_LEVELS:
            raise serializers.ValidationError('A request can wait for at most two approvers; make the others inform-only.')
        return sorted(levels, key=lambda row: row['level'])


class ApprovalGroupSerializer(serializers.ModelSerializer):
    branches = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.all(), many=True, required=False)
    role_templates = serializers.PrimaryKeyRelatedField(queryset=PermissionTemplate.objects.all(), many=True, required=False)
    org_units = serializers.PrimaryKeyRelatedField(queryset=OrgUnit.objects.all(), many=True, required=False)
    sites = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all(), many=True, required=False)

    class Meta:
        model = ApprovalGroup
        fields = [
            'id', 'name', 'description', 'priority', 'is_active', 'branch_kind', 'branches', 'role_templates', 'org_units',
            'chief_filter', 'site_filter', 'sites',
        ]
        read_only_fields = ['id']

    def validate_name(self, value: str) -> str:
        value = value.strip()
        clash = ApprovalGroup.objects.filter(name__iexact=value)
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError('Another group already has this name.')
        return value

    def validate(self, attrs):
        site_filter = attrs.get('site_filter', getattr(self.instance, 'site_filter', ''))
        sites = attrs.get('sites') if 'sites' in attrs else (list(self.instance.sites.all()) if self.instance else [])
        if site_filter == ApprovalGroup.SITE_LISTED and not sites:
            raise serializers.ValidationError({'sites': 'Pick at least one site, or choose another site rule.'})
        return attrs

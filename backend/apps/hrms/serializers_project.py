from rest_framework import serializers

from apps.accounts.models import User
from apps.hrms.models_project import Project, ProjectSiteAssignment

MAX_WORKERS_PER_REQUEST = 500


class ProjectSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source='branch.branch_name', read_only=True)
    project_manager_name = serializers.CharField(source='project_manager.full_name', read_only=True, default='')
    headcount = serializers.SerializerMethodField()
    status = serializers.ChoiceField(choices=Project.STATUSES, required=False)

    class Meta:
        model = Project
        fields = [
            'id', 'code', 'name', 'branch', 'branch_name', 'site_address', 'start_date', 'end_date',
            'project_manager', 'project_manager_name', 'status',
            'latitude', 'longitude', 'geofence_radius_meters', 'geofencing_enabled',
            'headcount', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'branch_name', 'project_manager_name', 'headcount', 'created_at', 'updated_at']

    def get_headcount(self, obj) -> int:
        counts = self.context.get('headcounts')
        return counts.get(obj.id, 0) if counts is not None else 0

    def validate(self, attrs):
        start = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        end = attrs.get('end_date', getattr(self.instance, 'end_date', None))
        if start and end and end < start:
            raise serializers.ValidationError('The end date cannot be before the start date.')
        enabled = attrs.get('geofencing_enabled', getattr(self.instance, 'geofencing_enabled', False))
        latitude = attrs.get('latitude', getattr(self.instance, 'latitude', None))
        longitude = attrs.get('longitude', getattr(self.instance, 'longitude', None))
        if enabled and (latitude is None or longitude is None):
            raise serializers.ValidationError('Set the site latitude and longitude before turning on the geofence.')
        if latitude is not None and not -90 <= latitude <= 90:
            raise serializers.ValidationError('Latitude must be between -90 and 90.')
        if longitude is not None and not -180 <= longitude <= 180:
            raise serializers.ValidationError('Longitude must be between -180 and 180.')
        return attrs


class SiteAssignmentSerializer(serializers.ModelSerializer):
    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    project_code = serializers.CharField(source='project.code', read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)

    class Meta:
        model = ProjectSiteAssignment
        fields = [
            'id', 'project', 'project_code', 'project_name', 'employee', 'employee_code', 'employee_name',
            'effective_from', 'effective_to', 'reason', 'created_at',
        ]
        read_only_fields = fields


class AssignWorkersSerializer(serializers.Serializer):
    """Assign or transfer one or many workers to a project from a date."""
    employees = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active=True), many=True, allow_empty=False,
    )
    effective_from = serializers.DateField()
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')

    def validate_employees(self, value):
        if len(value) > MAX_WORKERS_PER_REQUEST:
            raise serializers.ValidationError(f'Assign at most {MAX_WORKERS_PER_REQUEST} workers at a time.')
        return value


class EndAssignmentSerializer(serializers.Serializer):
    employee = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    last_day = serializers.DateField()

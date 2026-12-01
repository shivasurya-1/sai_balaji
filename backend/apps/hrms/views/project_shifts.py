"""Shifts at a project site.

GET/POST  /api/projects/<id>/shifts/                 list / add a shift (projects.manage to add)
PATCH     /api/projects/shifts/<shift id>/           rename, retime, set workers needed, deactivate
POST      /api/projects/shifts/<shift id>/assign/    {employee_ids: [...], effective_from}
GET       /api/projects/<id>/shift-availability/?date=YYYY-MM-DD
Projects are visible per projects_visible_to (own branch / region / company)."""
import logging
from datetime import date

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.hrms.models_project_shift import ProjectShift
from apps.hrms.services_project_shifts import ShiftAssignmentError, assign_to_shift, shift_availability
from apps.hrms.services_project_sites import projects_visible_to
from core.permissions import HasCompletedOnboardingStatus
from core.permissions import has_perm
from core.responses import error, first_error, success

logger = logging.getLogger(__name__)
_DENIED = 'You do not have permission to perform this action.'


class ProjectShiftSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectShift
        fields = ['id', 'project', 'name', 'start_time', 'end_time', 'workers_needed', 'is_active']
        read_only_fields = ['id', 'project']

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Give the shift a name.')
        return value

    def validate(self, attrs):
        start = attrs.get('start_time', getattr(self.instance, 'start_time', None))
        end = attrs.get('end_time', getattr(self.instance, 'end_time', None))
        if start is not None and start == end:
            raise serializers.ValidationError('The shift must end at a different time than it starts.')
        project = self.context.get('project') or getattr(self.instance, 'project', None)
        name = attrs.get('name')
        if name and project and ProjectShift.objects.filter(project=project, name__iexact=name).exclude(pk=getattr(self.instance, 'pk', None)).exists():
            raise serializers.ValidationError('This project already has a shift with that name.')
        return attrs


def _can_view(user) -> bool:
    return has_perm(user, 'projects.view') or has_perm(user, 'projects.manage')


def _project(user, pk):
    return projects_visible_to(user).filter(pk=pk).first()


class ProjectShiftListView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, pk):
        if not _can_view(request.user):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        project = _project(request.user, pk)
        if project is None:
            return error('Project not found.', http_status=status.HTTP_404_NOT_FOUND)
        shifts = ProjectShift.objects.filter(project=project)
        return success('Shifts.', ProjectShiftSerializer(shifts, many=True).data)

    def post(self, request, pk):
        if not has_perm(request.user, 'projects.manage'):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        project = _project(request.user, pk)
        if project is None:
            return error('Project not found.', http_status=status.HTTP_404_NOT_FOUND)
        serializer = ProjectShiftSerializer(data=request.data, context={'project': project})
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        shift = serializer.save(project=project)
        return success('Shift added.', ProjectShiftSerializer(shift).data, http_status=status.HTTP_201_CREATED)


class ProjectShiftDetailView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def patch(self, request, shift_pk):
        if not has_perm(request.user, 'projects.manage'):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        shift = ProjectShift.objects.filter(pk=shift_pk, project__in=projects_visible_to(request.user)).first()
        if shift is None:
            return error('Shift not found.', http_status=status.HTTP_404_NOT_FOUND)
        serializer = ProjectShiftSerializer(shift, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        serializer.save()
        return success('Shift updated.', serializer.data)


class ProjectShiftAssignView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def post(self, request, shift_pk):
        if not has_perm(request.user, 'projects.manage'):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        shift = ProjectShift.objects.select_related('project').filter(pk=shift_pk, project__in=projects_visible_to(request.user)).first()
        if shift is None:
            return error('Shift not found.', http_status=status.HTTP_404_NOT_FOUND)
        ids = request.data.get('employee_ids') or []
        if not isinstance(ids, list) or not ids:
            return error('Choose at least one worker.')
        try:
            effective_from = date.fromisoformat(str(request.data.get('effective_from') or date.today()))
        except ValueError:
            return error('Give the start date as YYYY-MM-DD.')
        employees = list(User.objects.filter(pk__in=ids, is_active=True))
        if len(employees) != len(set(map(str, ids))):
            return error('Some of the chosen workers were not found.')
        try:
            changed = assign_to_shift(employees, shift, effective_from, request.user)
        except ShiftAssignmentError as exc:
            return error(str(exc))
        return success(f'{changed} worker(s) put on {shift.name}.', {'changed': changed})


class ProjectShiftAvailabilityView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, pk):
        if not _can_view(request.user):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        project = _project(request.user, pk)
        if project is None:
            return error('Project not found.', http_status=status.HTTP_404_NOT_FOUND)
        try:
            day = date.fromisoformat(request.query_params.get('date') or date.today().isoformat())
        except ValueError:
            return error('Give the date as YYYY-MM-DD.')
        return success('Shift availability.', shift_availability(project, day))

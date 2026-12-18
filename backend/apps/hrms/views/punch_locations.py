"""
Extra punch locations of one employee (Sai Balaji, 17 Dec 2026).

GET /employees/<uuid>/punch-locations/  the extra branches/sites (employees.view) and the devices that take their punches
PUT /employees/<uuid>/punch-locations/  replace the list (employees.edit): {"branch_ids": [...], "project_ids": [...]}
"""
import logging

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.hrms.services_punch_locations import PunchLocationError, devices_of, locations_of, set_locations
from core.access import employee_in_scope, sees_all_branches
from core.permissions import HasCompletedOnboardingStatus
from core.permissions import has_perm as _has_perm
from core.responses import error, first_error, success

logger = logging.getLogger(__name__)

_DENIED = 'You do not have permission to perform this action.'


class PunchLocationsSerializer(serializers.Serializer):
    branch_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, default=list, max_length=50)
    project_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list, max_length=50)


def _payload(employee) -> dict:
    return {
        'master_branch': {'id': employee.branch_fk_id, 'name': employee.branch or ''},
        'locations': locations_of(employee),
        'devices': devices_of(employee),
    }


class EmployeePunchLocationsView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def _employee(self, request, employee_pk, permission: str):
        if not _has_perm(request.user, permission):
            return None, error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        employee = User.objects.filter(pk=employee_pk).first()
        if employee is None or not (sees_all_branches(request.user) or employee_in_scope(request.user, employee)):
            return None, error('Employee not found.', http_status=status.HTTP_404_NOT_FOUND)
        return employee, None

    def get(self, request, employee_pk):
        employee, problem = self._employee(request, employee_pk, 'employees.view')
        if problem:
            return problem
        return success('Punch locations.', _payload(employee))

    def put(self, request, employee_pk):
        employee, problem = self._employee(request, employee_pk, 'employees.edit')
        if problem:
            return problem
        serializer = PunchLocationsSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        try:
            set_locations(employee, serializer.validated_data['branch_ids'], serializer.validated_data['project_ids'],
                          request.user)
        except PunchLocationError as exc:
            return error(str(exc))
        return success('Punch locations saved.', _payload(employee))

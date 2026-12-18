"""
Settings > Approval rules > Groups. Who may use it: settings.edit holders (CanManageRoles), the same as the company-wide
approval rules. The rules themselves live in services_approval_group_admin / services_approval_groups.
"""
from __future__ import annotations

import logging

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts import services_approval_group_admin as admin
from apps.accounts.models import PermissionTemplate, User
from apps.accounts.models_approval_groups import ApprovalGroup
from apps.accounts.serializers_approval_groups import ApprovalGroupLevelsSerializer, ApprovalGroupSerializer
from apps.accounts.views.shared import CanManageRoles
from core.pagination import paginate, paginated_data
from core.responses import error, first_error, get_client_ip, success

logger = logging.getLogger(__name__)


def _group_or_404(group_id: str):
    group = ApprovalGroup.objects.filter(pk=group_id).first()
    return group, (None if group else error('Approval group not found.', http_status=status.HTTP_404_NOT_FOUND))


class ApprovalGroupListView(APIView):
    """GET the groups (paginated, in the order they are tried); POST a new group."""
    permission_classes = [IsAuthenticated, CanManageRoles]

    def get(self, request):
        page, paginator = paginate(ApprovalGroup.objects.order_by('priority', 'name'), request, default_page_size=20)
        return success('Approval groups retrieved.', data=paginated_data(paginator, page, [admin.serialize_group(g) for g in page]))

    def post(self, request):
        serializer = ApprovalGroupSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        group = admin.save_group(serializer, request.user, get_client_ip(request))
        logger.info('Approval group %s created by %s', group.pk, request.user.email)
        return success('Approval group created.', data=admin.serialize_group(group), http_status=status.HTTP_201_CREATED)


class ApprovalGroupDetailView(APIView):
    """GET / PATCH / DELETE one group."""
    permission_classes = [IsAuthenticated, CanManageRoles]

    def get(self, request, group_id: str):
        group, missing = _group_or_404(group_id)
        return missing or success('Approval group retrieved.', data=admin.serialize_group(group))

    def patch(self, request, group_id: str):
        group, missing = _group_or_404(group_id)
        if missing:
            return missing
        serializer = ApprovalGroupSerializer(group, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        group = admin.save_group(serializer, request.user, get_client_ip(request))
        logger.info('Approval group %s updated by %s', group.pk, request.user.email)
        return success('Approval group saved.', data=admin.serialize_group(group))

    def delete(self, request, group_id: str):
        group, missing = _group_or_404(group_id)
        if missing:
            return missing
        admin.delete_group(group, request.user, get_client_ip(request))
        logger.info('Approval group %s deleted by %s', group_id, request.user.email)
        return success('Approval group deleted.')


class ApprovalGroupLevelsView(APIView):
    """PUT the levels of one group for one workflow (replaced together; an empty list removes the workflow)."""
    permission_classes = [IsAuthenticated, CanManageRoles]

    def put(self, request, group_id: str):
        group, missing = _group_or_404(group_id)
        if missing:
            return missing
        serializer = ApprovalGroupLevelsSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        data = serializer.validated_data
        saved = admin.save_levels(group, data['workflow_type'], data['levels'], request.user, get_client_ip(request))
        logger.info('Approval group %s levels for %s saved by %s', group.pk, data['workflow_type'], request.user.email)
        return success('Approval levels saved.', data=saved)


class ApprovalRoutingSettingsView(APIView):
    """GET the editor's dropdown options and the fallback role; PATCH the fallback role (blank = company fallback route)."""
    permission_classes = [IsAuthenticated, CanManageRoles]

    def _payload(self) -> dict:
        row = admin.routing_settings()
        return {'fallback_template': str(row.fallback_template_id) if row.fallback_template_id else None, 'options': admin.options()}

    def get(self, request):
        return success('Approval routing settings retrieved.', data=self._payload())

    def patch(self, request):
        template_id = request.data.get('fallback_template')
        template = None
        if template_id:
            template = PermissionTemplate.objects.filter(pk=template_id).first()
            if template is None:
                return error('That role does not exist.')
        admin.save_fallback(template, request.user, get_client_ip(request))
        return success('Fallback approver saved.', data=self._payload())


class ApprovalRoutePreviewView(APIView):
    """GET ?employee=<id>&workflow=leave - which group applies to an employee and who would approve, without raising anything."""
    permission_classes = [IsAuthenticated, CanManageRoles]

    def get(self, request):
        from apps.accounts.services_request_routing import route_request
        from apps.accounts.services_approver_assignment import user_ref

        try:
            employee = User.objects.filter(pk=request.query_params.get('employee') or None).first()
        except (ValueError, ValidationError):
            employee = None
        workflow = request.query_params.get('workflow') or 'leave'
        if employee is None:
            return error('Employee not found.', http_status=status.HTTP_404_NOT_FOUND)
        if workflow not in admin.WORKFLOW_LABELS:
            return error('Unknown workflow.')
        route = route_request(employee, workflow)
        return success('Approval route previewed.', data={
            'group': route.group_name, 'starts_at_l2': route.starts_at_l2, 'note': route.skipped_note,
            'l1': user_ref(route.l1), 'l2': user_ref(route.l2), 'informed': [user_ref(person) for person in route.informed],
        })

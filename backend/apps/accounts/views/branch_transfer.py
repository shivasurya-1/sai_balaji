"""
Branch transfer (services_branch_transfer). Head Office HR only: the transfer permission is checked on every call.

    GET  employees/<employee_id>/branch-transfer/                       the person's dated branch history (paginated)
    POST employees/<employee_id>/branch-transfer/                       transfer from an effective date
    POST employees/<employee_id>/branch-transfer/<action_id>/reverse/   undo a transfer (a correction action, audit-logged)
"""
from __future__ import annotations

import logging

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, Position
from apps.accounts.models_actions import EmploymentAction
from apps.accounts.models_branch_history import EmployeeBranchHistory
from apps.accounts.services_branch_transfer import ACTION_CODE, TRANSFER_PERMISSION, BranchTransferError, transfer_branch
from apps.accounts.views.shared import _get_employee
from apps.branch.models import Branch
from core.access import employee_in_scope
from core.pagination import paginate, paginated_data
from core.permissions import has_perm
from core.responses import error, first_error, get_client_ip, success

logger = logging.getLogger(__name__)


class BranchTransferSerializer(serializers.Serializer):
    branch = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.all())
    effective_date = serializers.DateField()
    position = serializers.PrimaryKeyRelatedField(queryset=Position.objects.filter(is_active=True), required=False, allow_null=True)
    annual_ctc = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, allow_null=True)
    reason = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')


def _employee_for(request, employee_id: str):
    if not has_perm(request.user, TRANSFER_PERMISSION):
        return None, error('Only Head Office HR can transfer employees between branches.', http_status=status.HTTP_403_FORBIDDEN)
    employee = _get_employee(employee_id)
    if employee is None or not employee_in_scope(request.user, employee):
        return None, error('Employee not found.', http_status=status.HTTP_404_NOT_FOUND)
    return employee, None


def _history_row(row: EmployeeBranchHistory) -> dict:
    return {'id': str(row.pk), 'branch_id': row.branch_id, 'branch_name': row.branch.branch_name,
            'effective_from': row.effective_from.isoformat(), 'effective_to': row.effective_to.isoformat() if row.effective_to else None,
            'action_id': str(row.employment_action_id) if row.employment_action_id else None}


class BranchTransferView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, employee_id: str):
        employee, refusal = _employee_for(request, employee_id)
        if refusal:
            return refusal
        rows = EmployeeBranchHistory.objects.filter(employee=employee).select_related('branch').order_by('-effective_from')
        page, paginator = paginate(rows, request, default_page_size=20)
        return success('Branch history retrieved.', data=paginated_data(paginator, page, [_history_row(row) for row in page]))

    def post(self, request, employee_id: str):
        employee, refusal = _employee_for(request, employee_id)
        if refusal:
            return refusal
        serializer = BranchTransferSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        data = serializer.validated_data
        try:
            action = transfer_branch(employee, data['branch'], data['effective_date'], request.user, position=data.get('position'),
                                     annual_ctc=data.get('annual_ctc'), reason=data.get('reason', ''), ip=get_client_ip(request))
        except BranchTransferError as exc:
            return error(str(exc))
        return success(f'{employee.full_name} moves to {data["branch"].branch_name} from {data["effective_date"]:%d %b %Y}.',
                       data={'action_id': str(action.pk), 'status': action.status}, http_status=status.HTTP_201_CREATED)


class BranchTransferReverseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, employee_id: str, action_id):
        from apps.accounts.services_actions import ActionConflictError, reverse_employment_action

        employee, refusal = _employee_for(request, employee_id)
        if refusal:
            return refusal
        action = EmploymentAction.objects.filter(pk=action_id, employee=employee, action_type__code=ACTION_CODE).first()
        if action is None:
            return error('Transfer not found.', http_status=status.HTTP_404_NOT_FOUND)
        reason = (request.data.get('reason') or '').strip()
        if not reason:
            return error('Say why the transfer is being undone.')
        try:
            correction = reverse_employment_action(action, reason=reason[:100], created_by=request.user)
        except ActionConflictError as exc:
            return error(str(exc))
        AuditLog.objects.create(
            user=request.user, action='branch_transfer_reversed', module='employees', object_id=str(employee.pk),
            branch=employee.branch or '', changes={'employee_id': employee.employee_id, 'action_id': str(action.pk), 'reason': reason},
            ip_address=get_client_ip(request) or None,
        )
        logger.info('Branch transfer %s reversed by %s', action.pk, request.user.pk)
        return success('Transfer undone.', data={'correction_id': str(correction.pk)})

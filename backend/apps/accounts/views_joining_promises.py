"""
Promises made to employees at joining, for HR and Admin.

GET   /joining-promises/?show=due|open|closed|all&employee=<employee id>   the list, with counts
POST  /joining-promises/                                                   record one for someone already hired
POST  /joining-promises/<pk>/decision/                                     done, moved to another date, or not going ahead

Promises made while hiring are typed on the Hire form's Review step and created when the person is hired.
"""
from __future__ import annotations

import logging

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import JoiningPromise, User
from apps.accounts.services_joining_promises import (
    DECISIONS, VIEW_PERMISSION, JoiningPromiseError, decide, employees_visible_to, needing_attention, open_promises,
    promises_visible_to, record_promise,
)
from core.pagination import paginate, paginated_data
from core.permissions import has_perm
from core.responses import error, first_error, get_client_ip, success

logger = logging.getLogger(__name__)

_DENIED = 'You do not have permission to perform this action.'


class JoiningPromiseSerializer(serializers.ModelSerializer):
    employee_id = serializers.CharField(source='employee.employee_id')
    employee_name = serializers.CharField(source='employee.full_name')
    joined_on = serializers.DateField(source='employee.date_of_joining')
    kind_label = serializers.CharField(source='get_kind_display')
    status_label = serializers.CharField(source='get_status_display')
    recorded_by = serializers.CharField(source='created_by.full_name', default='')
    closed_by = serializers.CharField(source='closed_by.full_name', default='')
    days_left = serializers.SerializerMethodField()

    class Meta:
        model = JoiningPromise
        fields = ['id', 'employee_id', 'employee_name', 'joined_on', 'kind', 'kind_label', 'details', 'months', 'due_date',
                  'is_date_moved', 'days_left', 'status', 'status_label', 'note', 'recorded_by', 'closed_by', 'closed_at']

    def get_days_left(self, promise: JoiningPromise) -> int:
        return (promise.due_date - timezone.localdate()).days


class DecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=DECISIONS)
    note = serializers.CharField(required=False, allow_blank=True, default='', max_length=JoiningPromise.MAX_TEXT_LENGTH)
    due_date = serializers.DateField(required=False, allow_null=True, default=None)


class JoiningPromiseListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request):
        if not has_perm(request.user, VIEW_PERMISSION):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        visible = promises_visible_to(request.user)
        employee_id = request.query_params.get('employee', '').strip()
        if employee_id:
            visible = visible.filter(employee__employee_id=employee_id)
        today = timezone.localdate()
        attention = needing_attention(visible, today)
        shown = {
            'due': attention, 'open': open_promises(visible), 'all': visible,
            'closed': visible.exclude(status=JoiningPromise.STATUS_OPEN).order_by('-closed_at'),
        }.get(request.query_params.get('show', 'due'))
        if shown is None:
            return error('Choose which promises to show: due, open, closed or all.')
        page_obj, paginator = paginate(shown, request)
        data = paginated_data(paginator, page_obj, JoiningPromiseSerializer(page_obj.object_list, many=True).data)
        data['counts'] = {
            'open': open_promises(visible).count(), 'due': attention.count(), 'overdue': attention.filter(due_date__lt=today).count(),
        }
        return success('Joining promises retrieved.', data)

    def post(self, request: Request):
        if not has_perm(request.user, VIEW_PERMISSION):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        employee_id = str(request.data.get('employee') or '').strip()
        employee = User.objects.filter(employees_visible_to(request.user), employee_id=employee_id).first() if employee_id else None
        if employee is None:
            return error('Employee not found.', http_status=status.HTTP_404_NOT_FOUND)
        try:
            promise = record_promise(employee, request.data, request.user, get_client_ip(request))
        except JoiningPromiseError as exc:
            return error(str(exc))
        return success('Promise saved. You will be reminded before it is due.', JoiningPromiseSerializer(promise).data, http_status=201)


class JoiningPromiseDecisionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk):
        if not has_perm(request.user, VIEW_PERMISSION):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        promise = promises_visible_to(request.user).filter(pk=pk).first()
        if promise is None:
            return error('Promise not found.', http_status=status.HTTP_404_NOT_FOUND)
        serializer = DecisionSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        choice = serializer.validated_data
        try:
            promise = decide(promise, request.user, choice['decision'], note=choice['note'].strip(), new_date=choice['due_date'],
                             ip_address=get_client_ip(request))
        except JoiningPromiseError as exc:
            return error(str(exc))
        return success('Saved.', JoiningPromiseSerializer(promise).data)

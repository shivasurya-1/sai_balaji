"""Loan / salary advance requests.

Employee: GET/POST /payroll/my-loan-requests/ (POST {amount, reason, requested_installment?}),
          POST /payroll/my-loan-requests/<id>/cancel/ (while still waiting).
Admin:    GET /payroll/loan-requests/?status=pending, POST /payroll/loan-requests/<id>/approve/
          {monthly_installment, disbursement_date, note?} (creates the loan), POST .../reject/ {note}.
Deciding needs payroll.edit (Admin / Head Office HR) and the employee in the decider's data scope."""
import logging
from datetime import date
from decimal import Decimal, InvalidOperation

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, User
from apps.payroll.models import LoanRequest
from apps.payroll.notifications import _notify
from apps.payroll.services_loans import LoanRequestError, approve_loan_request, reject_loan_request, submit_loan_request
from core.access import employees_in_scope
from core.pagination import paginate, paginated_data
from core.permissions import HasCompletedOnboardingStatus, has_perm
from core.responses import error, get_client_ip, success

logger = logging.getLogger(__name__)


class LoanRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    decided_by_name = serializers.CharField(source='decided_by.full_name', read_only=True, default='')
    monthly_installment = serializers.DecimalField(source='loan.monthly_installment', max_digits=12, decimal_places=2,
                                                   read_only=True, default=None)

    class Meta:
        model = LoanRequest
        fields = ['id', 'employee', 'employee_name', 'employee_code', 'amount', 'requested_installment', 'reason', 'status',
                  'decision_note', 'decided_by_name', 'decided_at', 'loan', 'monthly_installment', 'created_at']


def _money(raw, field):
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, TypeError, ValueError):
        raise LoanRequestError(f'{field} must be a number.')
    return value


def _audit(request, action, row, changes):
    AuditLog.objects.create(user=request.user, action=action, module='payroll', object_id=str(row.id), changes=changes,
                            branch=row.employee.branch or '', ip_address=get_client_ip(request))


class MyLoanRequestsView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request):
        rows = LoanRequest.objects.select_related('employee', 'decided_by', 'loan').filter(employee=request.user)
        page_obj, paginator = paginate(rows, request)
        return success('Your loan requests.', paginated_data(paginator, page_obj, LoanRequestSerializer(page_obj.object_list, many=True).data))

    def post(self, request):
        try:
            amount = _money(request.data.get('amount'), 'Amount')
            raw_installment = request.data.get('requested_installment')
            installment = _money(raw_installment, 'Monthly repayment') if raw_installment not in (None, '') else None
            row = submit_loan_request(request.user, amount, str(request.data.get('reason', '')), installment)
        except LoanRequestError as exc:
            return error(str(exc))
        _audit(request, 'loan_requested', row, {'amount': str(row.amount)})
        return success('Request sent. Admin will decide and set the monthly repayment.', LoanRequestSerializer(row).data, http_status=201)


class CancelMyLoanRequestView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def post(self, request, pk):
        row = get_object_or_404(LoanRequest, pk=pk, employee=request.user)
        if row.status != LoanRequest.STATUS_PENDING:
            return error('Only a request still waiting can be cancelled.')
        row.status = LoanRequest.STATUS_CANCELLED
        row.save(update_fields=['status', 'updated_at'])
        _audit(request, 'loan_request_cancelled', row, {})
        return success('Request cancelled.', LoanRequestSerializer(row).data)


def _requests_for(user):
    return LoanRequest.objects.select_related('employee', 'decided_by', 'loan').filter(
        employee__in=User.objects.filter(employees_in_scope(user)))


class LoanRequestListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not has_perm(request.user, 'payroll.view'):
            return error('Access denied.', http_status=403)
        rows = _requests_for(request.user)
        if request.query_params.get('status'):
            rows = rows.filter(status=request.query_params['status'])
        page_obj, paginator = paginate(rows, request)
        return success('Loan requests.', paginated_data(paginator, page_obj, LoanRequestSerializer(page_obj.object_list, many=True).data))


class LoanRequestApproveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not has_perm(request.user, 'payroll.edit'):
            return error('Only Admin can approve loans and advances.', http_status=403)
        row = get_object_or_404(_requests_for(request.user), pk=pk)
        try:
            installment = _money(request.data.get('monthly_installment'), 'Monthly instalment')
            disbursement = date.fromisoformat(str(request.data.get('disbursement_date') or timezone.localdate()))
            approve_loan_request(row, request.user, monthly_installment=installment, disbursement_date=disbursement,
                                 note=str(request.data.get('note', '')))
        except ValueError as exc:   # LoanRequestError is a ValueError; a bad date too
            return error(str(exc) if isinstance(exc, LoanRequestError) else 'Give the date given as YYYY-MM-DD.')
        row.refresh_from_db()
        _audit(request, 'loan_request_approved', row, {'amount': str(row.amount), 'monthly_installment': str(installment),
                                                       'loan': str(row.loan_id)})
        _notify(row.employee, 'Loan / advance approved',
                f'Your request for {row.amount} is approved; {installment} a month will be recovered through payroll.', str(row.id))
        return success('Approved. The loan is created and payroll will recover the instalments.', LoanRequestSerializer(row).data)


class LoanRequestRejectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not has_perm(request.user, 'payroll.edit'):
            return error('Only Admin can decide loans and advances.', http_status=403)
        row = get_object_or_404(_requests_for(request.user), pk=pk)
        try:
            reject_loan_request(row, request.user, str(request.data.get('note', '')))
        except LoanRequestError as exc:
            return error(str(exc))
        _audit(request, 'loan_request_rejected', row, {'note': row.decision_note})
        _notify(row.employee, 'Loan / advance declined', f'Your request was declined: {row.decision_note}', str(row.id))
        return success('Request declined.', LoanRequestSerializer(row).data)

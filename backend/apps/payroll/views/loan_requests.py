"""Loan / salary advance requests.

Employee: GET/POST /payroll/my-loan-requests/ (POST {amount, reason, requested_installment?}),
          POST /payroll/my-loan-requests/<id>/cancel/ (while still waiting).
Admin:    GET /payroll/loan-requests/?status=pending, POST /payroll/loan-requests/<id>/approve/
          {monthly_installment, disbursement_date, note?} (creates the loan), POST .../reject/ {note}.
Deciding needs payroll.edit (Admin / Head Office HR) and the employee in the decider's data scope."""
import logging
from datetime import date
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, User
from apps.payroll.loan_access import LOANS_ADMIN_ONLY, is_loan_admin
from apps.payroll.models import LoanRequest, LoanType
from apps.payroll.notifications import _notify
from apps.payroll.services_loan_requests import approve_loan_request, reject_loan_request, submit_loan_request
from apps.payroll.services_loans import LoanRequestError
from core.access import employees_in_scope
from core.pagination import paginate, paginated_data
from core.permissions import HasCompletedOnboardingStatus
from core.responses import error, get_client_ip, success

logger = logging.getLogger(__name__)


class LoanRequestFeatureView(APIView):
    """Loan requests in the app exist only when LOAN_REQUESTS_ENABLED; otherwise these addresses answer 404."""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)   # sign-in and permissions first, so the answer tells an outsider nothing
        if not settings.LOAN_REQUESTS_ENABLED:
            raise Http404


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


class MyLoanRequestsView(LoanRequestFeatureView):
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


class CancelMyLoanRequestView(LoanRequestFeatureView):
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


class LoanRequestListView(LoanRequestFeatureView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_loan_admin(request.user, 'payroll.view'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        rows = _requests_for(request.user)
        if request.query_params.get('status'):
            rows = rows.filter(status=request.query_params['status'])
        search = (request.query_params.get('search') or '').strip()
        if search:
            rows = rows.filter(
                Q(employee__full_name__icontains=search)
                | Q(employee__employee_id__icontains=search)
                | Q(reason__icontains=search)
            )
        page_obj, paginator = paginate(rows, request)
        return success('Loan requests.', paginated_data(paginator, page_obj, LoanRequestSerializer(page_obj.object_list, many=True).data))


class LoanRequestApproveView(LoanRequestFeatureView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not is_loan_admin(request.user, 'payroll.edit'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        row = get_object_or_404(_requests_for(request.user), pk=pk)
        try:
            raw_installment = request.data.get('monthly_installment')
            raw_tenure = request.data.get('tenure_months')
            installment = _money(raw_installment, 'Monthly instalment') if raw_installment not in (None, '') else None
            try:
                tenure = int(raw_tenure) if raw_tenure not in (None, '') else None
            except (TypeError, ValueError) as exc:
                raise LoanRequestError('Tenure must be a whole number of months.') from exc
            if tenure is not None and tenure < 1:
                raise LoanRequestError('Tenure must be at least 1 month.')
            if installment is None and tenure is None:
                raise LoanRequestError('Monthly instalment or tenure months is required.')
            loan_type = None
            raw_type = request.data.get('loan_type')
            if raw_type:
                loan_type = LoanType.objects.filter(pk=raw_type, is_active=True).first()
                if loan_type is None:
                    raise LoanRequestError('Selected loan type is not active.')
            disbursement = date.fromisoformat(str(request.data.get('disbursement_date') or timezone.localdate()))
            note = str(request.data.get('note', ''))
            raw_rate = request.data.get('interest_rate')
            raw_start = request.data.get('first_due_date')
            approve_loan_request(
                row, request.user, monthly_installment=installment, tenure_months=tenure,
                loan_type=loan_type, disbursement_date=disbursement, note=note,
                interest_type=request.data.get('interest_type') or None,
                interest_rate=_money(raw_rate, 'Interest rate') if raw_rate not in (None, '') else None,
                first_due_date=date.fromisoformat(str(raw_start)) if raw_start else None,
            )
        except ValueError as exc:   # LoanRequestError is a ValueError; a bad date too
            return error(str(exc) if isinstance(exc, LoanRequestError) else 'Give the date given as YYYY-MM-DD.')
        row.refresh_from_db()
        changes = {'amount': str(row.amount), 'loan': str(row.loan_id), 'disbursement_date': disbursement.isoformat()}
        if installment is not None:
            changes['monthly_installment'] = str(installment)
        if tenure is not None:
            changes['tenure_months'] = tenure
        if row.decision_note:
            changes['note'] = row.decision_note
        _audit(request, 'loan_request_approved', row, changes)
        repay_label = f'{installment} a month' if installment is not None else f'{row.loan.tenure_months} monthly instalments'
        _notify(row.employee, 'Loan / advance approved',
                f'Your request for {row.amount} is approved; {repay_label} will be recovered through payroll.', str(row.id))
        return success('Approved. The loan is created and payroll will recover the instalments.', LoanRequestSerializer(row).data)


class LoanRequestRejectView(LoanRequestFeatureView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not is_loan_admin(request.user, 'payroll.edit'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        row = get_object_or_404(_requests_for(request.user), pk=pk)
        try:
            reject_loan_request(row, request.user, str(request.data.get('note', '')))
        except LoanRequestError as exc:
            return error(str(exc))
        _audit(request, 'loan_request_rejected', row, {'note': row.decision_note})
        _notify(row.employee, 'Loan / advance declined', f'Your request was declined: {row.decision_note}', str(row.id))
        return success('Request declined.', LoanRequestSerializer(row).data)

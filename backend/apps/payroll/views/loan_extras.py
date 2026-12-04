"""Loans & advances extras: summary KPIs, scoped activity logs, loan-type editing, and employee self-service loans."""
from decimal import Decimal

from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog
from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanRequest, LoanType
from apps.payroll.serializers_loans import (
    EmployeeLoanDetailSerializer, LoanTypeSerializer, LoanTypeWriteSerializer,
)
from apps.payroll.services_loans import SALARY_ADVANCE_CODE
from apps.payroll.views.loan_requests import _requests_for
from apps.payroll.views.loans import _visible_loans
from apps.payroll.views.shared import _is_admin, _resolve_user_branch
from core.pagination import paginate, paginated_data
from core.permissions import HasCompletedOnboardingStatus, has_perm
from core.responses import error, first_error, get_client_ip, success

LOAN_AUDIT_ACTIONS = (
    'loan_requested',
    'loan_request_cancelled',
    'loan_request_approved',
    'loan_request_rejected',
    'loan_created',
    'loan_emi_postponed',
    'loan_foreclosed',
    'loan_type_created',
    'loan_type_updated',
)

ACTION_LABELS = {
    'loan_requested': 'Loan request submitted',
    'loan_request_cancelled': 'Loan request cancelled',
    'loan_request_approved': 'Loan request approved',
    'loan_request_rejected': 'Loan request declined',
    'loan_created': 'Loan recorded',
    'loan_emi_postponed': 'EMI postponed',
    'loan_foreclosed': 'Loan foreclosed',
    'loan_type_created': 'Loan type created',
    'loan_type_updated': 'Loan type updated',
}


def _format_log_summary(log: AuditLog) -> str:
    changes = log.changes if isinstance(log.changes, dict) else {}
    action = log.action
    if action == 'loan_requested':
        return f"Requested ₹{changes.get('amount', '—')}"
    if action == 'loan_request_cancelled':
        return 'Employee cancelled pending request'
    if action == 'loan_request_approved':
        parts = [f"Approved ₹{changes.get('amount', '—')}"]
        if changes.get('monthly_installment'):
            parts.append(f"EMI ₹{changes['monthly_installment']}/mo")
        elif changes.get('tenure_months'):
            parts.append(f"{changes['tenure_months']} months")
        if changes.get('note'):
            parts.append(f"Note: {changes['note']}")
        return ' · '.join(parts)
    if action == 'loan_request_rejected':
        return f"Declined: {changes.get('note', '—')}"
    if action == 'loan_created':
        return f"Recorded ₹{changes.get('principal', '—')} over {changes.get('tenure_months', '—')} months"
    if action == 'loan_emi_postponed':
        return f"Moved EMI #{changes.get('installment', '?')} to #{changes.get('moved_to', '?')}"
    if action == 'loan_foreclosed':
        return f"Settled remaining balance ₹{changes.get('balance_settled', '0')} outside payroll"
    if action in ('loan_type_created', 'loan_type_updated'):
        return f"{changes.get('name', changes.get('code', 'Loan type'))}"
    return ACTION_LABELS.get(action, action.replace('_', ' ').title())


def _serialize_log(log: AuditLog) -> dict:
    actor = log.user
    return {
        'id': log.id,
        'action': log.action,
        'action_label': ACTION_LABELS.get(log.action, log.action.replace('_', ' ').title()),
        'summary': _format_log_summary(log),
        'actor_name': actor.full_name if actor else 'System',
        'actor_email': actor.email if actor else '',
        'object_id': log.object_id,
        'changes': log.changes or {},
        'branch': log.branch or '',
        'ip_address': log.ip_address,
        'created_at': log.created_at.isoformat(),
    }


def _scoped_loan_logs(user):
    qs = AuditLog.objects.select_related('user').filter(
        module='payroll', action__in=LOAN_AUDIT_ACTIONS,
    ).order_by('-created_at')
    if _is_admin(user):
        return qs
    branch = _resolve_user_branch(user)
    if not branch:
        return qs.none()
    return qs.filter(branch__iexact=branch.branch_name)


class LoanSummaryView(APIView):
    """GET /payroll/loans/summary/ — scoped KPI totals for the Loans & Advances workspace."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not has_perm(request.user, 'payroll.view'):
            return error('Access denied.', http_status=403)
        loans = _visible_loans(request.user)
        active = loans.filter(status=EmployeeLoan.STATUS_ACTIVE)
        totals = active.aggregate(
            principal=Sum('principal_amount'),
            outstanding=Sum('outstanding_balance'),
        )
        all_totals = loans.aggregate(
            principal=Sum('principal_amount'),
            outstanding=Sum('outstanding_balance'),
        )
        total_disbursed = all_totals['principal'] or Decimal('0')
        total_outstanding = totals['outstanding'] or Decimal('0')
        active_principal = totals['principal'] or Decimal('0')
        total_recovered = max(Decimal('0'), total_disbursed - (all_totals['outstanding'] or Decimal('0')))
        requests_qs = _requests_for(request.user)
        reserved_emis = LoanEmiSchedule.objects.filter(
            loan__in=active, status=LoanEmiSchedule.STATUS_PENDING, deducted_in_cycle__isnull=False,
        ).count()
        return success('Loan summary retrieved.', {
            'pending_requests': requests_qs.filter(status=LoanRequest.STATUS_PENDING).count(),
            'approved_requests': requests_qs.filter(status=LoanRequest.STATUS_APPROVED).count(),
            'rejected_requests': requests_qs.filter(status=LoanRequest.STATUS_REJECTED).count(),
            'active_loans': active.count(),
            'closed_loans': loans.filter(status=EmployeeLoan.STATUS_CLOSED).count(),
            'foreclosed_loans': loans.filter(status=EmployeeLoan.STATUS_FORECLOSED).count(),
            'total_principal_active': str(active_principal),
            'total_disbursed': str(total_disbursed),
            'total_outstanding': str(total_outstanding),
            'total_recovered': str(total_recovered),
            'reserved_emis_count': reserved_emis,
        })


class LoanAuditLogListView(APIView):
    """GET /payroll/loans/logs/?action=&search=&object_id= — scoped loan & advance activity log."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not has_perm(request.user, 'payroll.view'):
            return error('Access denied.', http_status=403)
        qs = _scoped_loan_logs(request.user)
        action = (request.query_params.get('action') or '').strip()
        if action:
            qs = qs.filter(action=action)
        object_id = (request.query_params.get('object_id') or '').strip()
        if object_id:
            qs = qs.filter(object_id=object_id)
        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(user__full_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(action__icontains=search)
                | Q(object_id__icontains=search)
                | Q(branch__icontains=search)
            )
        page_obj, paginator = paginate(qs, request)
        return success('Loan activity logs retrieved.', paginated_data(
            paginator, page_obj, [_serialize_log(row) for row in page_obj.object_list],
        ))


class LoanDetailLogsView(APIView):
    """GET /payroll/loans/<id>/logs/ — activity timeline for one loan and its originating request."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if not has_perm(request.user, 'payroll.view'):
            return error('Access denied.', http_status=403)
        loan = get_object_or_404(_visible_loans(request.user), pk=pk)
        object_ids = [str(loan.id)]
        request_ids = LoanRequest.objects.filter(loan=loan).values_list('id', flat=True)
        object_ids.extend(str(req_id) for req_id in request_ids)
        logs = AuditLog.objects.select_related('user').filter(
            module='payroll', action__in=LOAN_AUDIT_ACTIONS, object_id__in=object_ids,
        ).order_by('-created_at')
        return success('Loan logs retrieved.', [_serialize_log(row) for row in logs])


class LoanTypeDetailView(APIView):
    """PATCH /payroll/loan-types/<id>/ — update a loan type's limits, interest rate, or active state."""
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        if not has_perm(request.user, 'payroll.edit'):
            return error('Only payroll editors can manage loan types.', http_status=403)
        loan_type = get_object_or_404(LoanType, pk=pk)
        if loan_type.code == SALARY_ADVANCE_CODE:
            if 'is_active' in request.data and not request.data['is_active']:
                return error('The default Salary advance type cannot be deactivated.')
            if 'code' in request.data and str(request.data['code']).strip().upper() != SALARY_ADVANCE_CODE:
                return error('The default Salary advance code cannot be changed.')
        serializer = LoanTypeWriteSerializer(loan_type, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        updated = serializer.save()
        AuditLog.objects.create(
            user=request.user, action='loan_type_updated', module='payroll', object_id=str(updated.id),
            changes={'code': updated.code, 'name': updated.name, 'interest_type': updated.interest_type,
                     'interest_rate': str(updated.interest_rate), 'max_tenure_months': updated.max_tenure_months,
                     'is_active': updated.is_active},
            branch=request.user.branch or '', ip_address=get_client_ip(request),
        )
        return success('Loan type updated.', LoanTypeSerializer(updated).data)


class MyLoansView(APIView):
    """GET /payroll/my-loans/ — signed-in employee's own loans, balances, and EMI schedules."""
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request):
        loans = (
            EmployeeLoan.objects.filter(employee=request.user)
            .select_related('employee', 'loan_type', 'approved_by')
            .prefetch_related('emi_schedule__deducted_in_cycle')
            .order_by('-disbursement_date', '-created_at')
        )
        return success('Your loans retrieved.', EmployeeLoanDetailSerializer(loans, many=True).data)

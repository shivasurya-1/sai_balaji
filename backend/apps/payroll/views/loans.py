"""Loans and salary advances for Admin: list, record, view the EMI schedule, foreclose, postpone an instalment.

Instalments are recovered by payroll itself (services_loans: reserved when a cycle is processed, deducted when it is
paid). Only Admin opens any of this (loan_access.is_loan_admin)."""
import logging

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, User
from apps.payroll.loan_access import LOANS_ADMIN_ONLY, is_loan_admin
from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanType
from apps.payroll.notifications import _notify
from apps.payroll.serializers_loans import (
    EmployeeLoanDetailSerializer, EmployeeLoanSerializer, LoanCreateSerializer, LoanTypeSerializer, LoanTypeWriteSerializer,
)
from apps.payroll.services_loan_documents import rupees
from apps.payroll.services_loans import LoanRequestError, create_loan, foreclose_loan, postpone_emi, salary_advance_type
from core.pagination import paginate, paginated_data
from core.responses import error, first_error, get_client_ip, success

logger = logging.getLogger(__name__)


def _visible_loans(user):
    loans = (EmployeeLoan.objects.select_related('employee', 'loan_type', 'approved_by')
             .prefetch_related('emi_schedule__deducted_in_cycle', 'payments__recorded_by'))
    return loans if is_loan_admin(user) else loans.none()


def _audit(request, action, loan, changes):
    AuditLog.objects.create(user=request.user, action=action, module='payroll', object_id=str(loan.id), changes=changes,
                            branch=loan.employee.branch or '', ip_address=get_client_ip(request))


class LoanListCreateView(APIView):
    """GET /payroll/loans/?status=active&search=  ·  POST /payroll/loans/ (employee_code, principal_amount, ...)"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_loan_admin(request.user, 'payroll.view'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        loans = _visible_loans(request.user).order_by('-disbursement_date', 'employee__full_name')
        status = request.query_params.get('status')
        if status:
            loans = loans.filter(status=status)
        search = (request.query_params.get('search') or '').strip()
        if search:
            loans = loans.filter(Q(employee__full_name__icontains=search) | Q(employee__employee_id__icontains=search))
        page_obj, paginator = paginate(loans, request)
        return success('Loans retrieved.', paginated_data(paginator, page_obj, EmployeeLoanSerializer(page_obj.object_list, many=True).data))

    def post(self, request):
        if not is_loan_admin(request.user, 'payroll.edit'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        serializer = LoanCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        data = serializer.validated_data
        employee = User.objects.filter(employee_id__iexact=data['employee_code'].strip(), is_active=True).first()
        if employee is None:
            return error('No active employee with that code.')
        try:
            loan = create_loan(
                employee=employee, principal=data['principal_amount'], disbursement_date=data['disbursement_date'],
                approved_by=request.user, loan_type=data.get('loan_type'), tenure_months=data.get('tenure_months'),
                monthly_installment=data.get('monthly_installment'), notes=data.get('notes', ''),
                interest_type=data.get('interest_type'), interest_rate=data.get('interest_rate'), first_due_date=data.get('first_due_date'),
            )
        except LoanRequestError as exc:
            return error(str(exc))
        _audit(request, 'loan_created', loan, {'principal': str(loan.principal_amount), 'repayment_mode': loan.repayment_mode,
                                                'tenure_months': loan.tenure_months,
                                                'interest_type': loan.interest_type, 'interest_rate': str(loan.interest_rate)})
        logger.info('Loan %s recorded by %s', loan.id, request.user.pk)
        first = loan.emi_schedule.order_by('installment_number').first()
        recovery = (f'{rupees(first.emi_amount)} a month is deducted from {first.due_date:%d %b %Y}.' if first
                    else 'It is recovered from your salary as agreed with management.')
        _notify(employee, 'Loan recorded', f'{rupees(loan.principal_amount)} given on {loan.disbursement_date:%d %b %Y}. '
                f'{recovery} See Payslips for the balance.', str(loan.id))
        return success('Loan recorded.', EmployeeLoanDetailSerializer(loan).data, http_status=201)


class LoanDetailView(APIView):
    """GET /payroll/loans/<id>/ with its EMI schedule."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if not is_loan_admin(request.user, 'payroll.view'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        loan = get_object_or_404(_visible_loans(request.user), pk=pk)
        return success('Loan retrieved.', EmployeeLoanDetailSerializer(loan).data)


class LoanForecloseView(APIView):
    """POST /payroll/loans/<id>/foreclose/ — the balance was settled outside payroll; no more instalments."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not is_loan_admin(request.user, 'payroll.edit'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        loan = get_object_or_404(_visible_loans(request.user), pk=pk)
        if loan.status != EmployeeLoan.STATUS_ACTIVE:
            return error('Only an active loan can be closed.')
        if loan.emi_schedule.filter(status=LoanEmiSchedule.STATUS_PENDING, deducted_in_cycle__isnull=False).exists():
            return error('An instalment is on a payroll cycle that is not paid yet. Finish or cancel that cycle first.')
        if loan.employee_id == request.user.pk:
            return error('You cannot close your own loan. Ask another Admin.', http_status=403)
        balance = loan.outstanding_balance
        foreclose_loan(loan)
        _audit(request, 'loan_foreclosed', loan, {'balance_settled': str(balance)})
        return success('Loan closed.', EmployeeLoanDetailSerializer(loan).data)


class LoanEmiPostponeView(APIView):
    """POST /payroll/loans/emis/<id>/postpone/ — move one instalment to the end of the schedule."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not is_loan_admin(request.user, 'payroll.edit'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        row = get_object_or_404(LoanEmiSchedule.objects.select_related('loan__employee'), pk=pk)
        if row.loan.status != EmployeeLoan.STATUS_ACTIVE or row.status != LoanEmiSchedule.STATUS_PENDING or row.deducted_in_cycle_id:
            return error('Only a pending instalment that is not on a payroll cycle can be postponed.')
        if row.loan.employee_id == request.user.pk:
            return error('You cannot change your own loan. Ask another Admin.', http_status=403)
        try:
            added = postpone_emi(row)
        except LoanRequestError as exc:
            return error(str(exc))
        _audit(request, 'loan_emi_postponed', row.loan, {'installment': row.installment_number, 'moved_to': added.installment_number})
        return success('Instalment moved to the end of the schedule.', {'id': str(row.id), 'new_installment': added.installment_number})


class LoanTypeListView(APIView):
    """GET /payroll/loan-types/ — loan types (active by default; ?include_inactive=1 for all). POST creates a type."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_loan_admin(request.user, 'payroll.view'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        salary_advance_type()
        include_inactive = request.query_params.get('include_inactive') in ('1', 'true', 'yes')
        types = LoanType.objects.all() if include_inactive else LoanType.objects.filter(is_active=True)
        return success('Loan types retrieved.', LoanTypeSerializer(types.order_by('name'), many=True).data)

    def post(self, request):
        if not is_loan_admin(request.user, 'payroll.edit'):
            return error(LOANS_ADMIN_ONLY, http_status=403)
        serializer = LoanTypeWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        loan_type = serializer.save()
        AuditLog.objects.create(
            user=request.user, action='loan_type_created', module='payroll', object_id=str(loan_type.id),
            changes={'code': loan_type.code, 'name': loan_type.name, 'interest_type': loan_type.interest_type,
                     'interest_rate': str(loan_type.interest_rate), 'max_tenure_months': loan_type.max_tenure_months},
            branch=request.user.branch or '', ip_address=get_client_ip(request),
        )
        return success('Loan type created.', LoanTypeSerializer(loan_type).data, http_status=201)

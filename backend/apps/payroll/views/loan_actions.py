"""What Admin does with a running loan: change a month's amount, record a repayment outside payroll with its proof, close the loan,
and cancel a wrong entry. Papers and exports are in loan_documents.py.

Admin only (loan_access.is_loan_admin); reading also needs payroll.view and changing payroll.edit. Nobody changes their own loan."""
import logging
from datetime import date
from decimal import Decimal

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.payroll.loan_access import LOANS_ADMIN_ONLY, is_loan_admin
from apps.payroll.models import EmployeeLoan, EmployeePayslip, LoanEmiSchedule, LoanPayment, PayrollCycle
from apps.payroll.notifications import _notify
from apps.payroll.serializers_loans import EmployeeLoanDetailSerializer, LoanEmiSerializer
from apps.payroll.services_loan_changes import change_instalment, cycle_lock_reason, payoff, record_payment, void_payment
from apps.payroll.services_loan_preview import preview_change
from apps.payroll.services_loan_documents import rupees
from apps.payroll.services_loans import LoanRequestError
from apps.payroll.views.loans import _audit, _visible_loans
from core.responses import error, first_error, success

logger = logging.getLogger(__name__)


def loan_refusal(request, loan=None, *, perm='payroll.edit'):
    """The 403 for someone who may not do this, or None. Changing one's own loan is always refused."""
    if not is_loan_admin(request.user, perm):
        return error(LOANS_ADMIN_ONLY, http_status=403)
    if loan is not None and perm == 'payroll.edit' and loan.employee_id == request.user.pk:
        return error('You cannot change your own loan. Ask another Admin.', http_status=403)
    return None


def _fresh(request, loan) -> dict:
    return EmployeeLoanDetailSerializer(_visible_loans(request.user).get(pk=loan.pk)).data


class InstalmentAmountSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0'))
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    from_now_on = serializers.BooleanField(default=False)


class LoanInstalmentAmountView(APIView):
    """POST /payroll/loans/emis/<id>/amount/ {amount, reason, from_now_on}. 0 records the month as not paid."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        row = get_object_or_404(LoanEmiSchedule.objects.select_related('loan__employee'), pk=pk, loan__in=_visible_loans(request.user))
        refused = loan_refusal(request, row.loan)
        if refused:
            return refused
        serializer = InstalmentAmountSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        data, before = serializer.validated_data, row.emi_amount
        try:
            changed = change_instalment(row, data['amount'], reason=data['reason'], from_now_on=data['from_now_on'])
        except LoanRequestError as exc:
            return error(str(exc))
        _audit(request, 'loan_instalment_changed', row.loan, {
            'installment': changed.installment_number, 'from': str(before), 'to': f"{data['amount']:.2f}",
            'from_now_on': data['from_now_on'], 'reason': data['reason'], 'cycle': str(changed.deducted_in_cycle_id or '')})
        text = f"{rupees(data['amount'])} is deducted" if data['amount'] else 'Nothing is deducted'
        _notify(row.loan.employee, 'Loan deduction changed', f'{text} for the instalment due {changed.due_date:%d %b %Y}'
                f"{' and every month after it' if data['from_now_on'] else ''}.", str(row.loan_id))
        message = 'Monthly amount changed and the schedule updated.' if data['amount'] else 'Recorded as not paid this month. The amount stays due.'
        return success(message, _fresh(request, row.loan))


class LoanInstalmentPreviewView(APIView):
    """GET /payroll/loans/emis/<id>/amount/preview/?amount=&from_now_on=: the plan as it would become. Saves nothing."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        row = get_object_or_404(LoanEmiSchedule.objects.select_related('loan__employee'), pk=pk, loan__in=_visible_loans(request.user))
        serializer = InstalmentAmountSerializer(data=request.query_params)
        refused = loan_refusal(request, row.loan)
        if refused or not serializer.is_valid():
            return refused or error(first_error(serializer.errors))
        data = serializer.validated_data
        try:
            result = preview_change(row.loan_id, lambda: change_instalment(row, data['amount'], from_now_on=data['from_now_on']), cycle_id=row.deducted_in_cycle_id)
        except LoanRequestError as exc:
            return error(str(exc))
        return success('Preview of the new plan.', result)


class LoanPayoffView(APIView):
    """GET /payroll/loans/<id>/payoff/?on=YYYY-MM-DD: what settles the loan that day."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        refused = loan_refusal(request, perm='payroll.view')
        if refused:
            return refused
        loan = get_object_or_404(_visible_loans(request.user), pk=pk, status=EmployeeLoan.STATUS_ACTIVE)
        try:
            on = date.fromisoformat(request.query_params.get('on') or timezone.localdate().isoformat())
        except ValueError:
            return error('Give the date as YYYY-MM-DD.')
        due = payoff(loan, on)
        return success('Amount to close the loan.', {'on': on.isoformat(), **{key: str(due[key]) for key in ('principal', 'interest', 'total')}})


class LoanPaymentWriteSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    paid_on = serializers.DateField()
    method = serializers.CharField(max_length=20)
    reference_number = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    closes_loan = serializers.BooleanField(default=False)
    waive_interest = serializers.BooleanField(default=False)


class LoanPaymentPreviewView(APIView):
    """GET /payroll/loans/<id>/payments/preview/?amount=&paid_on=: the plan after a part payment. Saves nothing."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        loan = get_object_or_404(_visible_loans(request.user), pk=pk)
        serializer = LoanPaymentWriteSerializer(data={'amount': request.query_params.get('amount'), 'paid_on': request.query_params.get('paid_on'), 'method': 'cash'})
        refused = loan_refusal(request, loan)
        if refused or not serializer.is_valid():
            return refused or error(first_error(serializer.errors))
        try:
            result = preview_change(loan.pk, lambda: record_payment(loan, actor=request.user, **serializer.validated_data))
        except LoanRequestError as exc:
            return error(str(exc))
        return success('Preview of the new plan.', result)


class LoanPaymentCreateView(APIView):
    """POST /payroll/loans/<id>/payments/ (multipart, `proof` file): money received outside payroll; closes_loan settles it."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        loan = get_object_or_404(_visible_loans(request.user), pk=pk)
        refused = loan_refusal(request, loan)
        if refused:
            return refused
        serializer = LoanPaymentWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        try:
            payment = record_payment(loan, proof=request.FILES.get('proof'), actor=request.user, **serializer.validated_data)
        except LoanRequestError as exc:
            return error(str(exc))
        _audit(request, 'loan_closed' if payment.is_closing else 'loan_payment_recorded', loan, {
            'amount': str(payment.amount), 'method': LoanPayment.METHODS[payment.method], 'paid_on': payment.paid_on.isoformat(),
            'reference': payment.reference_number, 'has_proof': bool(payment.proof), 'interest_waived': str(payment.interest_waived), 'payment': str(payment.id)})
        logger.info('Loan %s repayment %s recorded by %s', loan.id, payment.id, request.user.pk)
        closing_text = ' Your loan is settled; nothing more will be deducted.' if payment.is_closing else ''
        _notify(loan.employee, 'Loan closed' if payment.is_closing else 'Loan repayment received',
                f'{rupees(payment.amount)} received on {payment.paid_on:%d %b %Y}.{closing_text}', str(loan.id))
        return success('Loan settled and closed.' if payment.is_closing else 'Repayment recorded and the schedule updated.',
                       _fresh(request, loan), http_status=201)


class LoanPaymentVoidView(APIView):
    """POST /payroll/loans/payments/<id>/void/ {reason}: a repayment recorded by mistake."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        payment = get_object_or_404(LoanPayment.objects.select_related('loan__employee'), pk=pk, loan__in=_visible_loans(request.user))
        refused = loan_refusal(request, payment.loan)
        if refused:
            return refused
        reason = str(request.data.get('reason', ''))
        try:
            void_payment(payment, reason=reason, actor=request.user)
        except LoanRequestError as exc:
            return error(str(exc))
        _audit(request, 'loan_payment_voided', payment.loan, {'amount': str(payment.amount), 'payment': str(payment.id), 'reason': reason[:255]})
        return success('Repayment cancelled and the balance corrected.', _fresh(request, payment.loan))


class CycleLoanRecoveriesView(APIView):
    """GET /payroll/cycles/<id>/loan-recoveries/: the loan deductions on this payroll, for Admin to check before it is finished."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        refused = loan_refusal(request, perm='payroll.view')
        if refused:
            return refused
        cycle = get_object_or_404(PayrollCycle, pk=pk)
        # Flexible loans are entered in their own card (loan_cycle_recovery.py); this lists the fixed instalments.
        rows = list(LoanEmiSchedule.objects.filter(deducted_in_cycle=cycle, loan__in=_visible_loans(request.user),
                                                   loan__repayment_mode=EmployeeLoan.MODE_SCHEDULE)
                    .select_related('loan__employee', 'loan__loan_type', 'deducted_in_cycle').order_by('loan__employee__full_name', 'due_date'))
        net = dict(EmployeePayslip.objects.filter(cycle=cycle, employee_id__in={row.loan.employee_id for row in rows}).values_list('employee_id', 'net_pay'))
        return success('Loan deductions on this payroll.', {'lock_reason': cycle_lock_reason(cycle) or '', 'rows': [{
            **LoanEmiSerializer(row).data, 'loan': str(row.loan_id), 'employee_name': row.loan.employee.full_name,
            'employee_code': row.loan.employee.employee_id, 'loan_type_name': row.loan.loan_type.name,
            'outstanding_balance': str(row.loan.outstanding_balance), 'net_pay': str(net.get(row.loan.employee_id, '')),
        } for row in rows]})

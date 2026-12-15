"""A loan's transaction history, signed papers, proofs and Excel exports (read only, Admin only)."""
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog
from apps.payroll.models import EmployeeLoan, LoanPayment
from apps.payroll.services_loan_documents import agreement_pdf, closure_pdf, loan_reference, loans_xlsx, statement_pdf
from apps.payroll.services_loan_statement import transactions_json
from apps.payroll.views.file_responses import file_response, stream_private_file
from apps.payroll.views.loan_actions import loan_refusal
from apps.payroll.views.loans import _visible_loans
from core.permissions import HasCompletedOnboardingStatus
from core.responses import error, get_client_ip, success

XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
EXPORT_MAX_LOANS = 5000
PDF_PAPERS = {'agreement': agreement_pdf, 'closure': closure_pdf, 'statement': statement_pdf}


class LoanTransactionsView(APIView):
    """GET /payroll/loans/<id>/transactions/: money given, deductions, repayments and missed months, with the balance after each."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        refused = loan_refusal(request, perm='payroll.view')
        if refused:
            return refused
        loan = get_object_or_404(_visible_loans(request.user), pk=pk)
        return success('Loan transactions.', transactions_json(loan))


class LoanPaymentProofView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        refused = loan_refusal(request, perm='payroll.view')
        if refused:
            return refused
        payment = get_object_or_404(LoanPayment, pk=pk, loan__in=_visible_loans(request.user))
        if not payment.proof:
            return error('No proof was attached to this payment.', http_status=404)
        return stream_private_file(payment.proof, payment.proof_name or 'proof')


class LoanDocumentView(APIView):
    """GET /payroll/loans/<id>/documents/<agreement|closure|statement|excel>/: the papers of one loan."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, kind):
        refused = loan_refusal(request, perm='payroll.view')
        if refused:
            return refused
        loan = get_object_or_404(_visible_loans(request.user), pk=pk)
        if kind == 'closure' and loan.status == EmployeeLoan.STATUS_ACTIVE:
            return error('The closure paper is available once the loan is closed.')
        name = f'{loan.employee.employee_id}_{loan_reference(loan)}'
        if kind == 'excel':
            return file_response(loans_xlsx([loan]), XLSX, f'{name}_statement.xlsx')
        if kind not in PDF_PAPERS:
            return error('Unknown document.', http_status=404)
        return file_response(PDF_PAPERS[kind](loan), 'application/pdf', f'{name}_{kind}.pdf')


class MyLoanStatementView(APIView):
    """GET /payroll/my-loans/<id>/statement/: the signed-in employee's own statement (PDF). Anyone else's loan is a 404."""
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, pk):
        loan = get_object_or_404(EmployeeLoan.objects.select_related('employee', 'loan_type'), pk=pk, employee=request.user)
        return file_response(statement_pdf(loan), 'application/pdf', f'{loan_reference(loan)}_statement.pdf')


class LoanExportView(APIView):
    """GET /payroll/loans/export/?status=&search=: every loan in scope with its totals and transactions, as Excel."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        refused = loan_refusal(request, perm='payroll.export')
        if refused:
            return refused
        loans = _visible_loans(request.user).order_by('employee__employee_id', 'disbursement_date')
        status, search = request.query_params.get('status'), (request.query_params.get('search') or '').strip()
        if status:
            loans = loans.filter(status=status)
        if search:
            loans = loans.filter(Q(employee__full_name__icontains=search) | Q(employee__employee_id__icontains=search))
        rows = list(loans[:EXPORT_MAX_LOANS])
        AuditLog.objects.create(user=request.user, action='loans_exported', module='payroll', object_id='loans', branch=request.user.branch or '',
                                changes={'loans': len(rows), 'status': status or 'all'}, ip_address=get_client_ip(request))
        return file_response(loans_xlsx(rows), XLSX, f'loans_and_advances_{timezone.localdate():%Y%m%d}.xlsx')

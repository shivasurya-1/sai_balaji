"""Recovery of flexible loans (no fixed EMI) entered at a payroll run (client decision, 17 Dec 2026).

GET  /payroll/cycles/<id>/flexible-loan-recoveries/  every running flexible loan of an employee on this payroll, with the
                                                     balance and what this payroll recovers.
POST /payroll/cycles/<id>/flexible-loan-recoveries/  {loan, amount}: recover `amount` on this payroll (0: nothing).

Admin only (loan_access.is_loan_admin), like the rest of Loans & Advances; nobody enters their own loan's recovery."""
import logging
from decimal import Decimal

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.payroll.models import PayrollCycle
from apps.payroll.services_loan_changes import cycle_lock_reason
from apps.payroll.services_loan_flexible import cycle_recovery_rows, set_cycle_recovery
from apps.payroll.services_loan_schedule import LoanRequestError
from apps.payroll.services_loan_statement import pay_month_label
from apps.payroll.views.loan_actions import loan_refusal
from apps.payroll.views.loans import _audit, _visible_loans
from core.responses import error, first_error, success

logger = logging.getLogger(__name__)


class RecoveryEntrySerializer(serializers.Serializer):
    loan = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0'))


def _answer(request, cycle, message: str):
    return success(message, {
        'lock_reason': cycle_lock_reason(cycle) or '', 'pay_month': pay_month_label(cycle),
        'rows': cycle_recovery_rows(cycle, _visible_loans(request.user)),
    })


class CycleFlexibleRecoveriesView(APIView):
    """One row per running flexible loan on this payroll (a payroll holds a branch's people, so the list is short)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        refused = loan_refusal(request, perm='payroll.view')
        if refused:
            return refused
        return _answer(request, get_object_or_404(PayrollCycle, pk=pk), 'Loans to recover on this payroll.')

    def post(self, request, pk):
        refused = loan_refusal(request)
        if refused:
            return refused
        cycle = get_object_or_404(PayrollCycle, pk=pk)
        serializer = RecoveryEntrySerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        data = serializer.validated_data
        loan = get_object_or_404(_visible_loans(request.user), pk=data['loan'])
        refused = loan_refusal(request, loan)
        if refused:
            return refused
        try:
            before, after = set_cycle_recovery(loan, cycle, data['amount'])
        except LoanRequestError as exc:
            return error(str(exc))
        if before != after:
            _audit(request, 'loan_recovery_entered', loan, {
                'cycle': str(cycle.id), 'pay_month': pay_month_label(cycle), 'from': f'{before:.2f}', 'to': f'{after:.2f}'})
            logger.info('Loan %s recovery on cycle %s set to %s by %s', loan.id, cycle.id, after, request.user.pk)
        return _answer(request, cycle, 'Recovery saved and the payslip updated.')

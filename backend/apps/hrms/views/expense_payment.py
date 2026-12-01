"""POST /api/expenses/<expense_number>/mark-paid/ {reference, paid_on?}

Records that an approved expense was paid outside payroll (bank transfer or cash). Sai Balaji pays expenses separately
from salary, so this is the normal way an expense is closed. Needs expenses.approve and the expense in the person's
scope; an expense already added to a payslip, or already paid, is refused."""
import logging
from datetime import date, datetime, time

from django.db import transaction
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog
from core.permissions import HasCompletedOnboardingStatus, has_perm
from core.responses import error, get_client_ip, success

from ..models import STATUS_APPROVED, Expense
from ..serializers import ExpenseSerializer
from .expenses import _can_access_expense

logger = logging.getLogger(__name__)


def _paid_moment(raw):
    """The paid date as an aware datetime (today when not given). Raises ValueError for a bad or future date."""
    if not raw:
        return timezone.now()
    paid_on = date.fromisoformat(str(raw))
    if paid_on > timezone.localdate():
        raise ValueError('The paid date cannot be in the future.')
    return timezone.make_aware(datetime.combine(paid_on, time(12, 0)))


class ExpenseMarkPaidView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def post(self, request, expense_number: int):
        if not has_perm(request.user, 'expenses.approve'):
            return error('Permission denied.', http_status=403)
        reference = str(request.data.get('reference', '')).strip()[:100]
        if not reference:
            return error('Give the payment reference (bank transaction number, or "Cash").')
        try:
            paid_at = _paid_moment(request.data.get('paid_on'))
        except ValueError as exc:
            return error(str(exc) if 'future' in str(exc) else 'Give the paid date as YYYY-MM-DD.')
        with transaction.atomic():
            expense = Expense.objects.select_for_update().select_related('employee').filter(
                expense_number=expense_number).first()
            if expense is None:
                return error('Expense not found.', http_status=404)
            if not _can_access_expense(request.user, expense) or expense.employee_id == request.user.id:
                return error('Permission denied.', http_status=403)
            if expense.status != STATUS_APPROVED:
                return error('Only an approved expense can be marked paid.', http_status=409)
            if expense.disbursed_in_payslip_id or expense.paid_at:
                return error('This expense is already paid.', http_status=409)
            expense.paid_at, expense.paid_by, expense.payment_reference = paid_at, request.user, reference
            expense.save(update_fields=['paid_at', 'paid_by', 'payment_reference', 'updated_at'])
        AuditLog.objects.create(user=request.user, action='expense_paid', module='expenses', object_id=str(expense.pk),
                                changes={'amount': str(expense.amount), 'reference': reference, 'paid_at': paid_at.isoformat()},
                                branch=expense.employee.branch or '', ip_address=get_client_ip(request))
        logger.info('Expense %s marked paid by %s', expense_number, request.user.email)
        expense.refresh_from_db()
        return success('Expense marked paid.', ExpenseSerializer(expense, context={'request': request}).data)

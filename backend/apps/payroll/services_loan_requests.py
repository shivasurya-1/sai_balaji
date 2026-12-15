"""Employees asking for a loan in the app, and HR deciding. Only used while LOAN_REQUESTS_ENABLED is on."""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.payroll.models import LoanRequest
from apps.payroll.services_loans import LoanRequestError, create_loan


def submit_loan_request(employee, amount: Decimal, reason: str, requested_installment=None):
    if amount <= 0:
        raise LoanRequestError('The amount must be more than zero.')
    if not (reason or '').strip():
        raise LoanRequestError('Say what the loan or advance is for.')
    if requested_installment is not None and (requested_installment <= 0 or requested_installment > amount):
        raise LoanRequestError('The monthly repayment must be more than zero and not more than the amount.')
    if LoanRequest.objects.filter(employee=employee, status=LoanRequest.STATUS_PENDING).exists():
        raise LoanRequestError('You already have a request waiting for a decision.')
    return LoanRequest.objects.create(employee=employee, amount=amount, reason=reason.strip()[:255],
                                      requested_installment=requested_installment)


@transaction.atomic
def approve_loan_request(loan_request, actor, *, monthly_installment: Decimal = None, disbursement_date,
                         note='', loan_type=None, tenure_months=None, interest_type=None, interest_rate=None, first_due_date=None):
    """Admin approves and sets the EMI: the loan is created and payroll starts recovering it."""
    loan_request = LoanRequest.objects.select_for_update().get(pk=loan_request.pk)
    if loan_request.status != LoanRequest.STATUS_PENDING:
        raise LoanRequestError('This request has already been decided.')
    if loan_request.employee_id == actor.pk:
        raise LoanRequestError('You cannot approve your own request.')
    loan = create_loan(
        employee=loan_request.employee, principal=loan_request.amount, disbursement_date=disbursement_date,
        approved_by=actor, loan_type=loan_type, tenure_months=tenure_months,
        monthly_installment=monthly_installment, interest_type=interest_type, interest_rate=interest_rate,
        first_due_date=first_due_date,
        notes=f'Requested by the employee: {loan_request.reason}'[:255],
    )
    loan_request.status = LoanRequest.STATUS_APPROVED
    loan_request.decided_by = actor
    loan_request.decided_at = timezone.now()
    loan_request.decision_note = (note or '').strip()[:255]
    loan_request.loan = loan
    loan_request.save()
    return loan_request


def reject_loan_request(loan_request, actor, note: str):
    if loan_request.status != LoanRequest.STATUS_PENDING:
        raise LoanRequestError('This request has already been decided.')
    if not (note or '').strip():
        raise LoanRequestError('Say why the request is declined.')
    loan_request.status = LoanRequest.STATUS_REJECTED
    loan_request.decided_by = actor
    loan_request.decided_at = timezone.now()
    loan_request.decision_note = note.strip()[:255]
    loan_request.save(update_fields=['status', 'decided_by', 'decided_at', 'decision_note', 'updated_at'])
    return loan_request

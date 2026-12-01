"""Payslip copies on request: the employee asks, HR uploads a signed and stamped scan (or says no)."""
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.payroll.models import EmployeePayslip, PayslipRequest
from apps.payroll.notifications import _notify
from core.file_validation import validate_file_content

MAX_SIGNED_COPY_BYTES = 5 * 1024 * 1024
SIGNED_COPY_TYPES = {'application/pdf', 'image/jpeg', 'image/png'}


class PayslipRequestError(ValueError):
    """A request or decision that cannot be done; the message is shown to the user."""


def request_payslip(employee, payslip_id, reason='') -> PayslipRequest:
    payslip = EmployeePayslip.objects.released().filter(pk=payslip_id, employee=employee).first()
    if payslip is None:
        raise PayslipRequestError('That payslip is not available yet.')
    if PayslipRequest.objects.filter(payslip=payslip, status=PayslipRequest.STATUS_ISSUED).exists():
        raise PayslipRequestError('A signed copy of this payslip has already been issued to you.')
    try:
        with transaction.atomic():
            return PayslipRequest.objects.create(employee=employee, payslip=payslip, reason=(reason or '').strip()[:255])
    except IntegrityError:
        raise PayslipRequestError('You have already asked for this payslip; HR will upload it soon.')


def check_signed_copy(upload) -> None:
    if upload is None:
        raise PayslipRequestError('Attach the signed and stamped payslip.')
    if upload.size > MAX_SIGNED_COPY_BYTES:
        raise PayslipRequestError('The file must be under 5 MB.')
    content_type = getattr(upload, 'content_type', '')
    if content_type not in SIGNED_COPY_TYPES:
        raise PayslipRequestError('Only PDF, JPG or PNG files are accepted.')
    problem = validate_file_content(upload, content_type)
    if problem:
        raise PayslipRequestError(problem)


@transaction.atomic
def issue_signed_copy(payslip_request: PayslipRequest, upload, actor) -> PayslipRequest:
    if payslip_request.status != PayslipRequest.STATUS_PENDING:
        raise PayslipRequestError('This request has already been answered.')
    check_signed_copy(upload)
    payslip_request.signed_file = upload
    payslip_request.signed_file_name = (getattr(upload, 'name', '') or 'payslip.pdf')[:255]
    payslip_request.status = PayslipRequest.STATUS_ISSUED
    payslip_request.decided_by = actor
    payslip_request.decided_at = timezone.now()
    payslip_request.save()
    _notify(payslip_request.employee, 'Your payslip is ready',
            'HR has uploaded the signed copy of the payslip you asked for. You can download it from Payslips.',
            str(payslip_request.id))
    return payslip_request


def reject_request(payslip_request: PayslipRequest, note: str, actor) -> PayslipRequest:
    if payslip_request.status != PayslipRequest.STATUS_PENDING:
        raise PayslipRequestError('This request has already been answered.')
    note = (note or '').strip()
    if not note:
        raise PayslipRequestError('Say why the request is declined.')
    payslip_request.status = PayslipRequest.STATUS_REJECTED
    payslip_request.decision_note = note[:255]
    payslip_request.decided_by = actor
    payslip_request.decided_at = timezone.now()
    payslip_request.save(update_fields=['status', 'decision_note', 'decided_by', 'decided_at', 'updated_at'])
    _notify(payslip_request.employee, 'Payslip request declined', f'HR declined your payslip request: {payslip_request.decision_note}',
            str(payslip_request.id))
    return payslip_request

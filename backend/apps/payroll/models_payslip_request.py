"""An employee's request for a copy of a payslip, issued by HR as a signed and stamped scan.

With PayrollSettings.payslip_access = 'on_request' employees see only their pay structure, no figures. To get a payslip they ask for
it; HR prints the system payslip, signs and stamps it, and uploads the scan. The employee can then download that
signed copy, and only that."""
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.storage import AuthenticatedImageKitStorage


def signed_payslip_upload_path(instance, filename):
    extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else 'pdf'
    return f'payslips/signed/{instance.employee_id}/{timezone.now():%Y%m}/{uuid.uuid4().hex}.{extension}'


class PayslipRequest(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_ISSUED = 'issued'
    STATUS_REJECTED = 'rejected'
    STATUSES = (STATUS_PENDING, STATUS_ISSUED, STATUS_REJECTED)  # house rule: no new `choices=`; services set only these

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payslip_requests')
    payslip = models.ForeignKey('payroll.EmployeePayslip', on_delete=models.CASCADE, related_name='requests')
    reason = models.CharField(max_length=255, blank=True, default='')
    status = models.CharField(max_length=10, default=STATUS_PENDING)
    signed_file = models.FileField(upload_to=signed_payslip_upload_path, storage=AuthenticatedImageKitStorage(),
                                   max_length=255, null=True, blank=True)
    signed_file_name = models.CharField(max_length=255, blank=True, default='')
    decision_note = models.CharField(max_length=255, blank=True, default='')
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='payslip_requests_decided')
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'payroll_payslip_requests'
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['payslip'], condition=models.Q(status='pending'),
                                               name='one_pending_request_per_payslip')]

    def __str__(self):
        return f'{self.employee_id} payslip request ({self.status})'

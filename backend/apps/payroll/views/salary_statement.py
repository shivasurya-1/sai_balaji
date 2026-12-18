"""GET /payroll/cycles/<cycle_pk>/salary-statement/ — the month's salary statement in the client's own sheet layout.

HR downloads it after pay is computed and before marking the run paid, checks it, and goes back to Earn. & Deduct. to
change anything. Same access rules as the other cycle files (payroll view/edit, own branch unless payroll admin,
payslips generated or later)."""
import logging

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.responses import error, get_client_ip
from apps.accounts.models import AuditLog
from apps.payroll.services_salary_statement_xlsx import build_salary_statement, salary_statement_filename
from .ecr import _get_authorized_cycle
from .file_responses import file_response

logger = logging.getLogger(__name__)

XLSX_CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


class CycleSalaryStatementDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, cycle_pk):
        cycle, denied = _get_authorized_cycle(request, cycle_pk, resource_label='salary sheet')
        if denied:
            return denied
        if not cycle.payslips.exists():
            return error('No payslips found for this cycle.', http_status=404)
        try:
            content, count = build_salary_statement(cycle)
        except Exception:
            logger.exception('Salary statement generation failed for cycle %s', cycle_pk)
            return error('Could not build the salary sheet. Please try again.', http_status=500)
        filename = salary_statement_filename(cycle)
        AuditLog.objects.create(
            user=request.user, action='payroll_salary_statement_downloaded', module='payroll', object_id=str(cycle.id),
            changes={'cycle_status': cycle.status, 'employees': count, 'file': filename},
            branch=cycle.branch.branch_name if cycle.branch_id else '', ip_address=get_client_ip(request),
        )
        logger.info('Salary statement downloaded for cycle %s by user %s', cycle_pk, request.user.pk)
        return file_response(content, XLSX_CONTENT_TYPE, filename)

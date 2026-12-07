"""API views for Bulk Employee Salary/CTC Import and Monthly/Prior Payroll Sheet Import."""
import logging

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.payroll.models import PayrollCycle
from apps.payroll.services_payroll_import import (
    build_payslip_import_template,
    build_salary_import_template,
    commit_payslip_import,
    commit_salary_import,
    parse_payslip_import_rows,
    parse_salary_import_rows,
)
from apps.payroll.views.shared import _is_admin, _resolve_user_branch
from core.permissions import has_perm as _has_perm
from core.responses import error, success

logger = logging.getLogger(__name__)
_XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def _authorize_cycle_for_import(request, cycle_pk):
    if not _has_perm(request.user, 'payroll.edit'):
        return None, error('Only HR admin can import payroll data.', http_status=403)
    cycle = get_object_or_404(PayrollCycle.objects.select_related('branch'), pk=cycle_pk)
    if not _is_admin(request.user):
        own_branch = _resolve_user_branch(request.user)
        user_branch_id = getattr(request.user, 'branch_fk_id', None) or (own_branch.pk if own_branch else None)
        if cycle.branch_id != user_branch_id:
            return None, error('You do not have access to this payroll cycle.', http_status=403)
    return cycle, None


class SalaryImportTemplateView(APIView):
    """GET /api/payroll/salary-setup/import-template/ — download Excel template for bulk CTC import."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not _has_perm(request.user, 'payroll.view') and not _has_perm(request.user, 'payroll.edit'):
            return error('You do not have permission to download this template.', http_status=403)
        content = build_salary_import_template()
        resp = HttpResponse(content, content_type=_XLSX_MIME)
        resp['Content-Disposition'] = 'attachment; filename="Salary_Setup_Import_Template.xlsx"'
        return resp


class SalaryBulkImportView(APIView):
    """POST /api/payroll/salary-setup/bulk-import/ — dry-run preview (?dry_run=1) or atomic bulk CTC import."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def post(self, request):
        if not _has_perm(request.user, 'payroll.edit'):
            return error('Only HR admin can import employee salaries.', http_status=403)
        uploaded = request.FILES.get('file')
        if not uploaded:
            return error('Please upload an Excel (.xlsx) or CSV (.csv) file.')

        dry_run = str(request.query_params.get('dry_run', '')).lower() in ('1', 'true', 'yes')
        try:
            result = parse_salary_import_rows(uploaded, user=request.user)
        except ValueError as exc:
            return error(str(exc))

        response_payload = {
            'dry_run': dry_run,
            'total_rows': result['total_rows'],
            'valid_count': result['valid_count'],
            'error_count': result['error_count'],
            'preview': result['preview'],
            'errors': result['errors'],
        }
        if dry_run:
            return success('Preview generated. Review before confirming import.', response_payload)
        if result['error_count'] > 0:
            return error(
                f"{result['error_count']} row(s) have errors. Fix them before importing.",
                data=response_payload,
            )
        if result['valid_count'] == 0:
            return error('No valid rows found to import.')

        imported = commit_salary_import(result['parsed'], user=request.user)
        logger.info('Bulk salary import committed (%d rows) by %s', imported, request.user.email)
        response_payload['imported_count'] = imported
        return success(f'Imported salary configuration for {imported} employee(s).', response_payload, http_status=201)


class CyclePayslipImportTemplateView(APIView):
    """GET /api/payroll/cycles/<cycle_pk>/import-template/ — download Excel template for a payroll cycle."""

    permission_classes = [IsAuthenticated]

    def get(self, request, cycle_pk):
        cycle, err = _authorize_cycle_for_import(request, cycle_pk)
        if err:
            return err
        content = build_payslip_import_template(cycle)
        period = cycle.cycle_start.strftime('%b_%Y') if cycle.cycle_start else 'cycle'
        resp = HttpResponse(content, content_type=_XLSX_MIME)
        resp['Content-Disposition'] = f'attachment; filename="Payroll_Import_{period}.xlsx"'
        return resp


class CyclePayslipBulkImportView(APIView):
    """POST /api/payroll/cycles/<cycle_pk>/import-payslips/ — preview (?dry_run=1) or import payslips into cycle."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def post(self, request, cycle_pk):
        cycle, err = _authorize_cycle_for_import(request, cycle_pk)
        if err:
            return err
        uploaded = request.FILES.get('file')
        if not uploaded:
            return error('Please upload an Excel (.xlsx) or CSV (.csv) file.')

        dry_run = str(request.query_params.get('dry_run', '')).lower() in ('1', 'true', 'yes')
        try:
            result = parse_payslip_import_rows(uploaded, cycle, user=request.user)
        except ValueError as exc:
            return error(str(exc))

        response_payload = {
            'dry_run': dry_run,
            'total_rows': result['total_rows'],
            'valid_count': result['valid_count'],
            'error_count': result['error_count'],
            'preview': result['preview'],
            'errors': result['errors'],
        }
        if dry_run:
            return success('Preview generated. Review before confirming import.', response_payload)
        if result['error_count'] > 0:
            return error(
                f"{result['error_count']} row(s) have errors. Fix them before importing.",
                data=response_payload,
            )
        if result['valid_count'] == 0:
            return error('No valid rows found to import.')

        counts = commit_payslip_import(result['parsed'], cycle, user=request.user)
        logger.info('Payroll sheet import committed (%s) for cycle %s by %s', counts, cycle.pk, request.user.email)
        response_payload.update(counts)
        return success(
            f"Imported {counts['total']} payslip(s) ({counts['created']} created, {counts['updated']} updated).",
            response_payload,
            http_status=201,
        )

"""Payslip copies on request.

Employee: POST /payroll/my-payslips/<payslip id>/request/, GET /payroll/my-payslip-requests/,
          GET /payroll/my-payslip-requests/<id>/file/ (the signed copy, once issued).
HR:       GET /payroll/payslip-requests/?status=pending, GET .../<id>/payslip-pdf/ (system payslip to print),
          POST .../<id>/issue/ (multipart `file`: the signed, stamped scan), POST .../<id>/reject/ {note},
          GET .../<id>/file/ (the uploaded copy)."""
import logging

import requests as http_requests
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog
from apps.payroll.models import PayslipRequest
from apps.payroll.serializers_payslip_request import PayslipRequestSerializer
from apps.payroll.services_payslip_requests import PayslipRequestError, issue_signed_copy, reject_request, request_payslip
from apps.payroll.views.payslips import payslip_pdf_response
from apps.payroll.views.shared import _is_admin, _resolve_user_branch
from core.pagination import paginate, paginated_data
from core.permissions import HasCompletedOnboardingStatus, has_perm
from core.responses import error, get_client_ip, success

logger = logging.getLogger(__name__)


def _requests_for_hr(user):
    rows = PayslipRequest.objects.select_related('employee', 'payslip__cycle', 'decided_by')
    if _is_admin(user):
        return rows
    branch = _resolve_user_branch(user)
    return rows.filter(employee__branch_fk=branch) if branch else rows.none()


def _audit(request, action, row, changes=None):
    AuditLog.objects.create(user=request.user, action=action, module='payroll', object_id=str(row.id), changes=changes or {},
                            branch=row.employee.branch or '', ip_address=get_client_ip(request))


def _stream_signed_copy(row):
    if not row.signed_file:
        return error('No signed copy has been uploaded yet.', http_status=404)
    try:
        upstream = http_requests.get(row.signed_file.url, stream=True, timeout=30)
        upstream.raise_for_status()
    except Exception:
        logger.exception('Signed payslip download failed for request %s', row.id)
        return error('File temporarily unavailable.', http_status=502)
    response = StreamingHttpResponse(upstream.iter_content(chunk_size=8192),
                                     content_type=upstream.headers.get('content-type', 'application/octet-stream'))
    name = (row.signed_file_name or 'payslip.pdf').replace('"', '')
    response['Content-Disposition'] = f'attachment; filename="{name}"'
    return response


# ── employee ──────────────────────────────────────────────────────────────────
class RequestMyPayslipView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def post(self, request, pk):
        if not has_perm(request.user, 'payroll.view_own'):
            return error('You do not have permission to view payslips.', http_status=403)
        try:
            row = request_payslip(request.user, pk, request.data.get('reason', ''))
        except PayslipRequestError as exc:
            return error(str(exc))
        return success('Request sent to HR.', PayslipRequestSerializer(row).data, http_status=201)


class MyPayslipRequestListView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request):
        rows = PayslipRequest.objects.select_related('employee', 'payslip__cycle', 'decided_by').filter(employee=request.user)
        page_obj, paginator = paginate(rows, request)
        return success('Your payslip requests.', paginated_data(paginator, page_obj, PayslipRequestSerializer(page_obj.object_list, many=True).data))


class MyPayslipRequestFileView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, pk):
        row = get_object_or_404(PayslipRequest.objects.select_related('employee'), pk=pk, employee=request.user,
                                status=PayslipRequest.STATUS_ISSUED)
        _audit(request, 'signed_payslip_downloaded', row)
        return _stream_signed_copy(row)


# ── HR ────────────────────────────────────────────────────────────────────────
class PayslipRequestListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not has_perm(request.user, 'payroll.view'):
            return error('Access denied.', http_status=403)
        rows = _requests_for_hr(request.user)
        status = request.query_params.get('status')
        if status:
            rows = rows.filter(status=status)
        page_obj, paginator = paginate(rows, request)
        return success('Payslip requests.', paginated_data(paginator, page_obj, PayslipRequestSerializer(page_obj.object_list, many=True).data))


class PayslipRequestPdfView(APIView):
    """The system payslip, for HR to print, sign and stamp."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if not has_perm(request.user, 'payroll.view'):
            return error('Access denied.', http_status=403)
        row = get_object_or_404(_requests_for_hr(request.user), pk=pk)
        return payslip_pdf_response(row.payslip)


class PayslipRequestFileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if not has_perm(request.user, 'payroll.view'):
            return error('Access denied.', http_status=403)
        return _stream_signed_copy(get_object_or_404(_requests_for_hr(request.user), pk=pk))


class PayslipRequestIssueView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        if not has_perm(request.user, 'payroll.edit'):
            return error('Only payroll editors can issue payslips.', http_status=403)
        row = get_object_or_404(_requests_for_hr(request.user), pk=pk)
        try:
            issue_signed_copy(row, request.FILES.get('file'), request.user)
        except PayslipRequestError as exc:
            return error(str(exc))
        _audit(request, 'signed_payslip_issued', row, {'file': row.signed_file_name})
        return success('Signed payslip uploaded. The employee can download it now.', PayslipRequestSerializer(row).data)


class PayslipRequestRejectView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def post(self, request, pk):
        if not has_perm(request.user, 'payroll.edit'):
            return error('Only payroll editors can answer payslip requests.', http_status=403)
        row = get_object_or_404(_requests_for_hr(request.user), pk=pk)
        try:
            reject_request(row, request.data.get('note', ''), request.user)
        except PayslipRequestError as exc:
            return error(str(exc))
        _audit(request, 'payslip_request_declined', row, {'note': row.decision_note})
        return success('Request declined.', PayslipRequestSerializer(row).data)

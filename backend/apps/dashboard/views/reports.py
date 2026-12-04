"""
Reports screen API.

  GET  /dashboard/reports/                    the reports the signed-in person may run, with their filters;
  GET  /dashboard/reports/<key>/download/     the report as a CSV file (built on the server, in the person's own scope);
  GET  /dashboard/reports/<key>/preview/      the first rows and the row count, so they can check before sending;
  GET  /dashboard/reports/recipients/?q=      active employees to send to (name, employee id, designation; never an email);
  POST /dashboard/reports/<key>/send/         email the report to chosen active employees.

Each report needs the permission of the module it reports on (see services_reports); this screen adds no access.
"""
from __future__ import annotations

from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.dashboard.services_report_delivery import (
    MAX_NOTE_LENGTH, MAX_RECIPIENTS, DeliveryRefused, email_report, filename_for, render_csv,
)
from apps.dashboard.services_report_formats import FORMATS, render_pdf, render_xlsx
from apps.dashboard.services_reports import MAX_ROWS, build_report, can_access_report, clean_params, get_report, reports_for
from apps.accounts.models import AuditLog
from core.permissions import HasCompletedOnboardingStatus
from core.responses import error, get_client_ip, success

PREVIEW_ROWS = 10
_DENIED = 'You do not have permission to run this report.'


def _catalog_entry(spec) -> dict:
    return {
        'key': spec.key, 'title': spec.title, 'description': spec.description,
        'filters': [{'key': f.key, 'label': f.label, 'kind': f.kind, 'default': f.default,
                     'options': [{'value': value, 'label': label} for value, label in f.all_options()]} for f in spec.filters],
        'email_omits': list(spec.sensitive_columns),
    }


def _spec_for(request, key: str):
    spec = get_report(key)
    if spec is None:
        return None, error('Report not found.', http_status=status.HTTP_404_NOT_FOUND)
    if not can_access_report(request.user, spec):
        return None, error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
    return spec, None


class ReportCatalogView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request):
        return success('Reports retrieved.', data={
            'reports': [_catalog_entry(spec) for spec in reports_for(request.user)],
            'limits': {'max_recipients': MAX_RECIPIENTS, 'max_note_length': MAX_NOTE_LENGTH, 'max_rows': MAX_ROWS},
        })


class ReportRecipientSearchView(APIView):
    """Who a report can be emailed to: active employees only. Needs at least one report permission; reveals no contact details."""
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request):
        if not reports_for(request.user):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        term = (request.query_params.get('q') or '').strip()
        if len(term) < 2:
            return success('Type at least two characters.', data={'results': []})
        people = (User.objects.filter(is_active=True).exclude(employee_id='').exclude(email='').exclude(pk=request.user.pk)
                  .filter(Q(full_name__icontains=term) | Q(employee_id__icontains=term)).order_by('full_name')[:10])
        return success('Employees retrieved.', data={'results': [
            {'id': str(person.pk), 'employee_id': person.employee_id, 'name': person.full_name or person.email, 'designation': person.designation}
            for person in people]})


class ReportPreviewView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, key: str):
        spec, refusal = _spec_for(request, key)
        if refusal:
            return refusal
        data = build_report(request.user, spec, request.query_params.dict())
        return success('Report preview retrieved.', data={'headers': data.headers, 'rows': data.rows[:PREVIEW_ROWS], 'row_count': len(data.rows)})


def _filters_text(spec, raw: dict) -> str:
    """The filters as people read them ('Pay cycle: 21 Oct 2026 – 20 Nov 2026'), for the heading of a PDF."""
    cleaned = clean_params(spec, raw)
    parts = []
    for item in spec.filters:
        if item.key in cleaned:
            labels = dict(item.all_options())
            parts.append(f'{item.label}: {labels.get(str(cleaned[item.key]), cleaned[item.key])}')
    return ', '.join(parts)


class ReportDownloadView(APIView):
    """?file_type=csv (default), xlsx or pdf."""
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, key: str):
        spec, refusal = _spec_for(request, key)
        if refusal:
            return refusal
        file_format = request.query_params.get('file_type') or 'csv'   # not 'format': DRF reserves it for renderers
        if file_format not in FORMATS:
            return error('file_type must be csv, xlsx or pdf.')
        raw = request.query_params.dict()
        data = build_report(request.user, spec, raw)
        if file_format == 'xlsx':
            body = render_xlsx(data, spec.title)
        elif file_format == 'pdf':
            body = render_pdf(data, spec.title, _filters_text(spec, raw))
        else:
            body = render_csv(data)
        content_type, extension = FORMATS[file_format]
        response = HttpResponse(body, content_type=content_type)
        response['Content-Disposition'] = f'attachment; filename="{filename_for(spec).rsplit(".", 1)[0]}.{extension}"'
        AuditLog.objects.create(user=request.user, action='report_downloaded', module='reports', object_id=spec.key,
                                changes={'format': file_format, 'rows': len(data.rows), 'filters': _filters_text(spec, raw)},
                                branch=getattr(request.user, 'branch', '') or '', ip_address=get_client_ip(request))
        return response


class ReportSendView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def post(self, request, key: str):
        spec, refusal = _spec_for(request, key)
        if refusal:
            return refusal
        body = request.data if isinstance(request.data, dict) else {}
        try:
            outcome = email_report(request.user, spec, body.get('filters') or {}, body.get('recipients'), str(body.get('note') or ''),
                                   get_client_ip(request))
        except DeliveryRefused as exc:
            return error(exc.message, http_status=exc.http_status)
        data = {'sent': len(outcome.sent), 'failed': len(outcome.failed), 'rows': outcome.row_count}
        if not outcome.sent:
            return error('The email could not be sent. Check the email (SMTP) settings and try again.', data=data,
                         http_status=status.HTTP_502_BAD_GATEWAY)
        message = f'Report emailed to {len(outcome.sent)} {"person" if len(outcome.sent) == 1 else "people"}.'
        if outcome.failed:
            message += f' {len(outcome.failed)} could not be reached.'
        return success(message, data=data)

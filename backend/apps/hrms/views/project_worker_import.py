"""
Assigning many workers to a project from Excel (projects.manage).

GET   /projects/<id>/workers/import/sample/       the sample workbook, with the people who can be assigned
POST  /projects/<id>/workers/import/?dry_run=1    check a filled sheet and say what would happen; saves nothing
POST  /projects/<id>/workers/import/              check it again and save it, all or nothing
"""
from django.http import HttpResponse
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.hrms.services_project_site_import import (
    ACTION_ALREADY_HERE,
    ACTION_MOVE,
    build_worker_import_template,
    check_worker_sheet,
    save_worker_rows,
)
from apps.hrms.services_project_sites import SiteAssignmentError, projects_visible_to
from core.file_utils import _XLSX_MIME
from core.permissions import HasCompletedOnboardingStatus, has_perm
from core.responses import error, get_client_ip, success


def _managed_project(request, pk):
    """(project, None), or (None, the error response) when this person may not assign workers to it."""
    if not has_perm(request.user, 'projects.manage'):
        return None, error('You do not have permission to perform this action.', http_status=status.HTTP_403_FORBIDDEN)
    project = projects_visible_to(request.user).filter(pk=pk).first()
    if project is None:
        return None, error('Project not found.', http_status=status.HTTP_404_NOT_FOUND)
    return project, None


def _row_data(row) -> dict:
    return {
        'employee_code': row.employee.employee_id,
        'employee_name': row.employee.full_name,
        'effective_from': str(row.effective_from),
        'action': row.action,
        'moves_from': row.latest.project.name if row.action == ACTION_MOVE else '',
    }


class ProjectWorkerImportSampleView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, pk):
        project, refusal = _managed_project(request, pk)
        if refusal:
            return refusal
        response = HttpResponse(build_worker_import_template(request.user, project), content_type=_XLSX_MIME)
        response['Content-Disposition'] = 'attachment; filename="assign_workers_sample.xlsx"'
        return response


class ProjectWorkerImportView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]
    parser_classes = [MultiPartParser]

    def post(self, request, pk):
        project, refusal = _managed_project(request, pk)
        if refusal:
            return refusal
        uploaded = request.FILES.get('file')
        if not uploaded:
            return error('Choose the filled Excel file first.')
        try:
            rows, errors = check_worker_sheet(uploaded, request.user, project)
        except ValueError as exc:
            return error(str(exc))
        already_here = sum(row.action == ACTION_ALREADY_HERE for row in rows)
        result = {
            'total_rows': len(rows) + len(errors), 'to_assign': len(rows) - already_here, 'already_here': already_here,
            'rows': [_row_data(row) for row in rows], 'errors': errors,
        }
        if request.query_params.get('dry_run') == '1':
            return success('Sheet checked. Nothing has been saved yet.', result)
        if errors:
            return error(f'{len(errors)} row(s) need fixing. Nothing was saved.', data=result)
        try:
            assigned = save_worker_rows(rows, project, request.user, uploaded.name, get_client_ip(request))
        except SiteAssignmentError as exc:
            return error(str(exc))
        return success(f'{assigned} worker(s) assigned.', {**result, 'assigned': assigned})

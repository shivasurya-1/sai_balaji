"""
Projects (sites) and their workforce.

GET/POST   /projects/                              list (projects.view) / add (projects.manage)
GET/PATCH  /projects/<id>/                         one project / edit it (projects.manage)
GET/POST   /projects/<id>/workers/                 workers at the site on a date / assign or transfer workers to it
POST       /projects/<id>/workers/end/             take a worker off the site after a last day
GET        /projects/employees/<id>/site-history/  every site one employee has worked at
"""
import logging
from datetime import date

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, User
from apps.hrms.models_project import Project, ProjectSiteAssignment
from apps.hrms.serializers_project import (
    AssignWorkersSerializer,
    EndAssignmentSerializer,
    ProjectSerializer,
    SiteAssignmentSerializer,
)
from apps.hrms.services_project_sites import (
    SiteAssignmentError,
    assign_to_project,
    end_assignment,
    headcounts,
    projects_visible_to,
    workers_at,
)
from core.access import branch_names_in_scope, sees_all_branches
from core.pagination import paginate, paginated_data
from core.permissions import HasCompletedOnboardingStatus
from core.permissions import has_perm as _has_perm
from core.responses import error, first_error, get_client_ip, success

logger = logging.getLogger(__name__)

_DENIED = 'You do not have permission to perform this action.'


def _can_view(user) -> bool:
    return _has_perm(user, 'projects.view') or _has_perm(user, 'projects.manage')


def _branch_in_scope(user, branch) -> bool:
    """A non-admin manager of projects may only work inside their own branch."""
    if sees_all_branches(user):
        return True
    return bool(branch) and _branch_in_scope_name(user, branch.branch_name)


def _visible_project(user, pk):
    return projects_visible_to(user).filter(pk=pk).first()


def _parse_date(raw: str | None) -> date | None:
    if not raw:
        return date.today()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


class ProjectListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request):
        if not _can_view(request.user):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        projects = projects_visible_to(request.user)
        if project_status := request.query_params.get('status'):
            projects = projects.filter(status=project_status)
        if branch_id := request.query_params.get('branch'):
            projects = projects.filter(branch_id=branch_id) if branch_id.isdigit() else projects.none()
        if search := (request.query_params.get('search') or '').strip():
            from django.db.models import Q
            projects = projects.filter(Q(name__icontains=search) | Q(code__icontains=search))
        page_obj, paginator = paginate(projects, request)
        counts = headcounts(p.id for p in page_obj.object_list)
        data = ProjectSerializer(page_obj.object_list, many=True, context={'headcounts': counts}).data
        return success('Projects retrieved.', paginated_data(paginator, page_obj, data))

    def post(self, request):
        if not _has_perm(request.user, 'projects.manage'):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        serializer = ProjectSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        if not _branch_in_scope(request.user, serializer.validated_data['branch']):
            return error('You can only add projects to your own branch.', http_status=status.HTTP_403_FORBIDDEN)
        project = serializer.save(created_by=request.user)
        AuditLog.objects.create(
            user=request.user, action='project_created', module='projects', object_id=str(project.id),
            changes={'code': project.code, 'name': project.name, 'branch': project.branch.branch_name},
            ip_address=get_client_ip(request),
        )
        return success('Project added.', ProjectSerializer(project).data, http_status=status.HTTP_201_CREATED)


class ProjectDetailView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, pk):
        if not _can_view(request.user):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        project = _visible_project(request.user, pk)
        if project is None:
            return error('Project not found.', http_status=status.HTTP_404_NOT_FOUND)
        return success('Project retrieved.', ProjectSerializer(project, context={'headcounts': headcounts([project.id])}).data)

    def patch(self, request, pk):
        if not _has_perm(request.user, 'projects.manage'):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        project = _visible_project(request.user, pk)
        if project is None:
            return error('Project not found.', http_status=status.HTTP_404_NOT_FOUND)
        before = ProjectSerializer(project).data
        serializer = ProjectSerializer(project, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        new_branch = serializer.validated_data.get('branch', project.branch)
        if not _branch_in_scope(request.user, new_branch):
            return error('You can only move projects within your own branch.', http_status=status.HTTP_403_FORBIDDEN)
        serializer.save()
        after = ProjectSerializer(project).data
        changed = {key: [str(before[key]), str(after[key])] for key in after if before.get(key) != after[key] and key != 'updated_at'}
        AuditLog.objects.create(
            user=request.user, action='project_updated', module='projects', object_id=str(project.id),
            changes=changed, ip_address=get_client_ip(request),
        )
        return success('Project updated.', after)


class ProjectWorkersView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, pk):
        if not _can_view(request.user):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        project = _visible_project(request.user, pk)
        if project is None:
            return error('Project not found.', http_status=status.HTTP_404_NOT_FOUND)
        on = _parse_date(request.query_params.get('on'))
        if on is None:
            return error('on must be a date in YYYY-MM-DD format.')
        rows = workers_at(project, on).select_related('project').order_by('employee__full_name')
        page_obj, paginator = paginate(rows, request)
        data = SiteAssignmentSerializer(page_obj.object_list, many=True).data
        return success('Workers retrieved.', paginated_data(paginator, page_obj, data))

    def post(self, request, pk):
        if not _has_perm(request.user, 'projects.manage'):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        project = _visible_project(request.user, pk)
        if project is None:
            return error('Project not found.', http_status=status.HTTP_404_NOT_FOUND)
        serializer = AssignWorkersSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        employees = serializer.validated_data['employees']
        if not sees_all_branches(request.user):
            outside = [e for e in employees if (e.branch or '').strip().lower() != project.branch.branch_name.strip().lower()]
            if outside:
                return error('You can only assign workers from the project\'s own branch.', http_status=status.HTTP_403_FORBIDDEN)
        try:
            created = assign_to_project(
                employees, project, serializer.validated_data['effective_from'], request.user,
                serializer.validated_data['reason'],
            )
        except SiteAssignmentError as exc:
            return error(str(exc))
        return success(
            f'{len(created)} worker(s) assigned.',
            {'assigned': SiteAssignmentSerializer(created, many=True).data, 'already_there': len(employees) - len(created)},
        )


class ProjectWorkerEndView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def post(self, request, pk):
        if not _has_perm(request.user, 'projects.manage'):
            return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
        project = _visible_project(request.user, pk)
        if project is None:
            return error('Project not found.', http_status=status.HTTP_404_NOT_FOUND)
        serializer = EndAssignmentSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        employee = serializer.validated_data['employee']
        if not ProjectSiteAssignment.objects.filter(project=project, employee=employee, effective_to__isnull=True).exists():
            return error('This worker is not currently at this project.')
        try:
            row = end_assignment(employee, serializer.validated_data['last_day'], request.user)
        except SiteAssignmentError as exc:
            return error(str(exc))
        return success('Worker taken off the site.', SiteAssignmentSerializer(row).data)


class EmployeeSiteHistoryView(APIView):
    permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]

    def get(self, request, employee_pk):
        employee = User.objects.filter(pk=employee_pk).first()
        if employee is None:
            return error('Employee not found.', http_status=status.HTTP_404_NOT_FOUND)
        if employee.pk != request.user.pk:
            if not _can_view(request.user):
                return error(_DENIED, http_status=status.HTTP_403_FORBIDDEN)
            if not sees_all_branches(request.user) and not _branch_in_scope_name(request.user, employee.branch):
                return error('Employee not found.', http_status=status.HTTP_404_NOT_FOUND)
        rows = ProjectSiteAssignment.objects.select_related('project', 'employee').filter(employee=employee)
        page_obj, paginator = paginate(rows, request)
        data = SiteAssignmentSerializer(page_obj.object_list, many=True).data
        return success('Site history retrieved.', paginated_data(paginator, page_obj, data))


def _branch_in_scope_name(user, branch_name: str | None) -> bool:
    own = (getattr(user, 'branch', '') or '').strip().lower()
    names = {name.strip().lower() for name in (branch_names_in_scope(user) or [])} | {own}
    return bool(own) and (branch_name or '').strip().lower() in names

"""Performance pay held back by payroll: who has pay held, and releasing it into a payroll month."""
import logging
from datetime import date

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, User
from apps.payroll.services_performance_hold import HoldReleaseError, held_balances, release_holds
from apps.payroll.views.shared import _is_admin, _resolve_user_branch
from core.pagination import paginate, paginated_data
from core.permissions import has_perm
from core.responses import error, get_client_ip, success

logger = logging.getLogger(__name__)


def _employees_for(user):
    employees = User.objects.all()
    if _is_admin(user):
        return employees
    branch = _resolve_user_branch(user)
    return employees.filter(branch_fk=branch) if branch else employees.none()


class PerformanceHoldListView(APIView):
    """GET /payroll/performance-holds/ — employees with performance pay still held, and how much."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not has_perm(request.user, 'payroll.view'):
            return error('Access denied.', http_status=403)
        rows = held_balances(_employees_for(request.user))
        page_obj, paginator = paginate(rows, request)
        results = [{
            'employee': str(row['employee_id']), 'employee_name': row['employee__full_name'],
            'employee_code': row['employee__employee_id'], 'total_held': str(row['total']), 'months': row['months'],
        } for row in page_obj.object_list]
        return success('Held performance pay retrieved.', paginated_data(paginator, page_obj, results))


class PerformanceHoldReleaseView(APIView):
    """POST /payroll/performance-holds/release/ {employee, month: YYYY-MM} — pay back everything held, as an addition."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not has_perm(request.user, 'payroll.edit'):
            return error('Only payroll editors can release held pay.', http_status=403)
        employee = _employees_for(request.user).filter(pk=request.data.get('employee')).first()
        if employee is None:
            return error('Employee not found in your branch.')
        try:
            year, month = (int(part) for part in str(request.data.get('month', '')).split('-')[:2])
            month_start = date(year, month, 1)
        except (TypeError, ValueError):
            return error('Choose the payroll month to release into (YYYY-MM).')
        try:
            adjustment = release_holds(employee, month_start, request.user)
        except HoldReleaseError as exc:
            return error(str(exc))
        AuditLog.objects.create(user=request.user, action='performance_pay_released', module='payroll', object_id=str(employee.id),
                                changes={'amount': str(adjustment.amount), 'month': month_start.isoformat()},
                                branch=employee.branch or '', ip_address=get_client_ip(request))
        logger.info('Held performance pay released for %s by %s', employee.pk, request.user.pk)
        return success('Held pay released. It is added to that month\'s payroll.',
                       {'amount': str(adjustment.amount), 'month': month_start.isoformat()})

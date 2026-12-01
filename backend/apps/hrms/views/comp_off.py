"""Comp off granted by an admin to one employee (requirements 3.4: "Admin can grant comp off to an individual employee").

GET  /api/leave/comp-off/?employee=<uuid>   grants within the caller's scope, with what is left of each
POST /api/leave/comp-off/                   {employee_code, work_date, days: 0.5 | 1, reason, expiry_days?}
Needs comp_off.grant (Admin, Head Office HR) or settings.edit; the employee must be in the caller's data scope."""
import logging
from datetime import date
from decimal import Decimal

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, User
from apps.hrms.models_leave_ledger import LeaveTransaction
from apps.hrms.services_comp_off import CompOffError, _get_comp_off_type, _unused_by_lot, grant_comp_off
from core.access import employee_in_scope, employees_in_scope
from core.pagination import paginate, paginated_data
from core.permissions import has_perm
from core.responses import error, get_client_ip, success

logger = logging.getLogger(__name__)


def _can_grant(user) -> bool:
    return has_perm(user, 'comp_off.grant') or has_perm(user, 'settings.edit')


class CompOffGrantView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not _can_grant(request.user):
            return error('Access denied.', http_status=403)
        lots = (LeaveTransaction.objects.select_related('employee', 'created_by')
                .filter(leave_type=_get_comp_off_type(), txn_type=LeaveTransaction.TXN_COMP_OFF_EARNED,
                        employee__in=User.objects.filter(employees_in_scope(request.user)))
                .order_by('-effective_date', '-created_at'))
        if request.query_params.get('employee'):
            lots = lots.filter(employee_id=request.query_params['employee'])
        page_obj, paginator = paginate(lots, request)
        unused = {}
        rows = []
        today = date.today()
        for lot in page_obj.object_list:
            if lot.employee_id not in unused:
                unused[lot.employee_id] = _unused_by_lot(lot.employee, lot.leave_type)
            left = unused[lot.employee_id].get(lot.id, Decimal('0'))
            expired = bool(lot.expiry_date and lot.expiry_date < today)
            rows.append({
                'id': str(lot.id), 'employee': str(lot.employee_id), 'employee_name': lot.employee.full_name,
                'employee_code': lot.employee.employee_id, 'work_date': lot.effective_date.isoformat(),
                'days': str(lot.quantity), 'days_left': str(Decimal('0') if expired else left),
                'expires_on': lot.expiry_date.isoformat() if lot.expiry_date else None,
                'status': 'expired' if expired else ('used' if left <= 0 else 'available'),
                'reason': lot.reason, 'granted_by': lot.created_by.full_name if lot.created_by_id else '',
            })
        return success('Comp off grants.', paginated_data(paginator, page_obj, rows))

    def post(self, request):
        if not _can_grant(request.user):
            return error('Only Admin or Head Office HR can grant comp off.', http_status=403)
        code = str(request.data.get('employee_code', '')).strip()
        employee = User.objects.filter(employee_id__iexact=code, is_active=True).first() if code else None
        if employee is None or not employee_in_scope(request.user, employee):
            return error('No active employee with that code in your scope.')
        if employee.pk == request.user.pk:
            return error('You cannot grant comp off to yourself.')
        try:
            work_date = date.fromisoformat(str(request.data.get('work_date', '')))
        except ValueError:
            return error('Give the day worked as YYYY-MM-DD.')
        if work_date > date.today():
            return error('Comp off is granted for a day already worked.')
        days = str(request.data.get('days', '1'))
        if days not in ('0.5', '1', '1.0'):
            return error('Comp off is half a day (0.5) or a full day (1).')
        try:
            expiry_days = int(request.data.get('expiry_days') or 60)
        except (TypeError, ValueError):
            return error('expiry_days must be a whole number of days.')
        if not 1 <= expiry_days <= 365:
            return error('Comp off must expire within 1 to 365 days.')
        reason = str(request.data.get('reason', '')).strip()[:255]
        if not reason:
            return error('Say what the comp off is for (e.g. worked on the Sunday site visit).')
        try:
            lot = grant_comp_off(employee, work_date=work_date, is_full_day=days != '0.5',
                                 hours_worked=None if days != '0.5' else 4, expiry_days=expiry_days, reason=reason,
                                 created_by=request.user)
        except CompOffError as exc:
            return error(str(exc))
        AuditLog.objects.create(user=request.user, action='comp_off_granted', module='leave', object_id=str(employee.pk),
                                changes={'work_date': work_date.isoformat(), 'days': str(lot.quantity), 'reason': reason},
                                branch=employee.branch or '', ip_address=get_client_ip(request))
        logger.info('Comp off %s day(s) granted to %s by %s', lot.quantity, employee.pk, request.user.pk)
        return success(f'{lot.quantity} day(s) of comp off granted to {employee.full_name}.',
                       {'id': str(lot.id), 'days': str(lot.quantity), 'expires_on': lot.expiry_date.isoformat()}, http_status=201)

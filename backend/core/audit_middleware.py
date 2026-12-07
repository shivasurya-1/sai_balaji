"""Records every successful write (POST/PUT/PATCH/DELETE) to the views listed in AUDITED_VIEW_MODULES.

These views change pay, leave, separation or HR tickets but never wrote an audit row of their own. Each write is
recorded with who did it, the view, the object and the IP address. Only the NAMES of the submitted fields are kept,
never their values, so salary figures, PAN or bank details never reach the audit log."""
import logging

logger = logging.getLogger(__name__)

AUDITED_VIEW_MODULES = {
    'apps.hrms.views.separation': 'separation',
    'apps.hrms.views.separation_workflow': 'separation',
    'apps.hrms.views.carry_forward': 'leave',
    'apps.hrms.views.leave_policy': 'leave',
    'apps.hrms.views.hr_help': 'hr_help',
    'apps.payroll.views.settings': 'payroll',
    'apps.payroll.views.statutory': 'payroll',
    'apps.payroll.views.statutory_revisions': 'payroll',
    'apps.payroll.views.branch_config': 'payroll',
    'apps.payroll.views.employee_salary': 'payroll',
    'apps.payroll.views.payslips': 'payroll',
    'apps.payroll.views.adjustments': 'payroll',
    'apps.payroll.views.tax_declarations': 'payroll',
    'apps.payroll.views.tax_config': 'payroll',
    'apps.payroll.views.payroll_import': 'payroll',
    'apps.attendance.views.working_hours': 'attendance',
    'apps.attendance.views.weekly_off': 'attendance',
    'apps.attendance.views.overtime_rules': 'attendance',
    'apps.attendance.views.punch_rules': 'attendance',
    'apps.attendance.views.late_mark_lop': 'attendance',
    # Review Cases: decisions can confirm, extend or end probation and raise pay changes or promotions.
    'apps.performance.views.cases': 'performance',
    'apps.performance.views.case_inputs': 'performance',
    'apps.performance.views.case_cycles': 'performance',
    'apps.performance.views.case_settings': 'performance',
    'apps.performance.views.case_results': 'performance',
    'apps.performance.views.case_probation': 'performance',
    'apps.performance.views.case_pay': 'performance',
}
WRITE_METHODS = {'POST', 'PUT', 'PATCH', 'DELETE'}


def _audited_view(request):
    """(module label, view name, url kwargs) when the request goes to an audited view, else None."""
    from django.urls import Resolver404, resolve
    try:
        match = resolve(request.path_info)
    except Resolver404:
        return None
    view = getattr(match.func, 'view_class', None) or getattr(match.func, 'cls', None)
    module = AUDITED_VIEW_MODULES.get(getattr(view, '__module__', ''))
    return (module, view.__name__, match.kwargs) if module else None


def _field_names(request) -> list[str]:
    try:
        data = request.POST if request.POST else None
        if data is None and request.content_type == 'application/json' and request.body:
            import json
            data = json.loads(request.body)
        return sorted(str(key) for key in data.keys())[:50] if hasattr(data, 'keys') else []
    except Exception:   # an unreadable body must never break the response
        return []


class WriteAuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        audited = _audited_view(request) if request.method in WRITE_METHODS else None
        fields = _field_names(request) if audited else []   # read before the view consumes the stream
        response = self.get_response(request)
        if audited and response.status_code < 400:
            self._record(request, response, audited, fields)
        return response

    def _record(self, request, response, audited, fields):
        module, view_name, kwargs = audited
        user = getattr(request, 'user', None)   # DRF sets the authenticated user back onto the Django request
        if not getattr(user, 'is_authenticated', False):
            return
        try:
            from apps.accounts.models import AuditLog
            from core.responses import get_client_ip
            AuditLog.objects.create(
                user=user, action=f'{request.method.lower()}:{view_name}'[:100], module=module,
                object_id=str(next(iter(kwargs.values()), ''))[:100],
                changes={'path': request.path[:200], 'fields': fields, 'status': response.status_code},
                branch=getattr(user, 'branch', '') or '', ip_address=get_client_ip(request),
            )
        except Exception:
            logger.exception('Write audit failed for %s %s', request.method, request.path)

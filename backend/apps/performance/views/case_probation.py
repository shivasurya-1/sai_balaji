"""Probation reviews (Admin only): the pipeline of probations ending soon, starting one now, and running the daily rule now."""
import logging

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.pagination import paginate, paginated_data
from core.responses import error, success

from ..serializers_cases import case_detail
from ..services_case_probation import open_probation_case, probation_pipeline, reviews_from, run_probation_rule
from ..services_cases import CaseError, has_company_review_scope, is_review_admin
from .cases import DENIED, _employee_in_scope

logger = logging.getLogger(__name__)
MAX_DAYS_AHEAD = 365


class ProbationPipelineView(APIView):
    """GET ?days=90&search=name — everyone whose probation ends within that many days, or has ended without a decision."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        try:
            days = min(MAX_DAYS_AHEAD, max(0, int(request.query_params.get('days', 90))))
        except ValueError:
            days = 90
        search = request.query_params.get('search', '')[:100]
        page, paginator = paginate(probation_pipeline(days, search, user=request.user), request, default_page_size=50)
        data = {**paginated_data(paginator, page, list(page)), 'joined_from': reviews_from().isoformat()}
        return success('Probation pipeline retrieved.', data)


class ProbationStartView(APIView):
    """POST {"employee": "<id or code>"} — open that person's probation review now."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        employee = _employee_in_scope(request.data.get('employee'), request.user)
        if employee is None:
            return error('Choose the employee.')
        try:
            case = open_probation_case(employee, actor=request.user, reason='Started by Admin')
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        return success('Probation review started.', case_detail(case, request.user), http_status=201)


class ReviewAutomationRunView(APIView):
    """POST — run the daily review rules now (the scheduler runs them every morning; useful where no scheduler runs)."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not has_company_review_scope(request.user):  # opens reviews across every branch
            return error(DENIED, http_status=403)
        from ..services_case_reminders import run_reminders
        result = {**run_probation_rule(), 'reminders': run_reminders()}
        logger.info('Review automation run by %s: %s', request.user.email, result)
        opened = len(result['opened'])
        sent = sum(result['reminders'].values())
        message = (f'{opened} probation review(s) opened' if opened else 'No new probation reviews') + f'; {sent} reminder(s) sent.'
        return success(message, result)

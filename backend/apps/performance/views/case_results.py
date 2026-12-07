"""Results: Admin shares a decided review with the employee; the employee sees and acknowledges it; PDFs for both."""
import logging

from django.http import HttpResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.pagination import paginate, paginated_data
from core.responses import error, success

from ..services_case_pdf import review_pdf
from ..services_case_results import acknowledge, employee_result, my_results, share_result
from ..services_cases import CaseError, is_case_admin, is_review_admin
from .cases import DENIED, _admin_case, _case_or_none

logger = logging.getLogger(__name__)


class ReviewShareView(APIView):
    """POST — Admin shares the decided result with the employee."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        case = _admin_case(pk, request.user)
        if case is None:
            return error('Review not found.', http_status=404)
        try:
            share_result(case, actor=request.user)
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        return success('Result shared with the employee.')


class MyReviewResultsView(APIView):
    """GET — the signed-in employee's shared results (no inputs)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        page, paginator = paginate(my_results(request.user), request)
        return success('Your review results.', paginated_data(paginator, page, list(page)))


class ReviewAcknowledgeView(APIView):
    """POST — the employee acknowledges their shared result."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        case = _case_or_none(pk)
        if case is None:
            return error('Review not found.', http_status=404)
        try:
            acknowledge(case, user=request.user)
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        case.refresh_from_db()
        return success('Thank you — acknowledged.', employee_result(case))


class ReviewPdfView(APIView):
    """GET — the PDF. Admin: the full Admin copy, or ?copy=employee for the employee's copy. The employee: their own shared
    result only (never the Admin copy)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        case = _case_or_none(pk)
        decision = getattr(case, 'decision', None) if case else None
        is_admin = bool(case and is_case_admin(request.user, case))
        is_own_shared = bool(case and decision and decision.shared_at and case.employee_id == request.user.pk)
        if decision is None or not (is_admin or is_own_shared):
            return error('Review not found.', http_status=404)
        for_admin = is_admin and request.query_params.get('copy') != 'employee' and case.employee_id != request.user.pk
        response = HttpResponse(review_pdf(case, for_admin=for_admin), content_type='application/pdf')
        suffix = 'admin' if for_admin else 'result'
        response['Content-Disposition'] = f'attachment; filename="{case.number}-{suffix}.pdf"'
        logger.info('Review PDF %s (%s) downloaded by %s', case.number, suffix, request.user.email)
        return response

"""Review Cases: list, start, open, decide, close, and the suggested people (Admin only, except opening a case you were asked on)."""
import logging
from datetime import date

from django.db.models import Q
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.pagination import paginate, paginated_data
from core.responses import error, success

from ..models_cases import CASE_GENERAL, ReviewCase
from ..serializers_cases import case_detail, case_summary
from ..services_case_inputs import can_open_case
from ..services_case_people import suggested_people
from ..services_cases import CaseError, close_case, decide_case, is_case_admin, is_review_admin, open_case, scope_cases

logger = logging.getLogger(__name__)
DENIED = 'Only Admin can do this.'
DECISION_FIELDS = ('extend_to', 'annual_ctc', 'reason', 'position')


def _parse_date(value, label: str):
    if value in (None, ''):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise CaseError(f'{label} must be a date (YYYY-MM-DD).') from exc


def _case_or_none(pk):
    return ReviewCase.objects.select_related('employee', 'opened_by').filter(pk=pk).first()


def _admin_case(pk, user):
    """The case, if `user` is a review admin whose scope covers its employee; otherwise None (answered as not found)."""
    case = _case_or_none(pk)
    return case if case is not None and is_case_admin(user, case) else None


def _employee_in_scope(identifier, user):
    """The employee named by `identifier` if `user` may act on them (their branch / region / company), else None."""
    from core.access import employee_in_scope
    employee = _employee(identifier)
    return employee if employee is not None and employee_in_scope(user, employee) else None


def _employee(identifier):
    from apps.accounts.models import User
    if not identifier:
        return None
    query = Q(employee_id=str(identifier))
    try:
        import uuid
        query |= Q(pk=uuid.UUID(str(identifier)))
    except ValueError:
        pass
    return User.objects.filter(query).first()


class ReviewCaseListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        cases = scope_cases(request.user, ReviewCase.objects.select_related('employee', 'opened_by').prefetch_related('requests'))
        status = request.query_params.get('status')
        if status:
            cases = cases.filter(status=status)
        search = (request.query_params.get('q') or '').strip()
        if search:
            cases = cases.filter(Q(employee__full_name__icontains=search) | Q(employee__employee_id__icontains=search)
                                 | Q(number__icontains=search))
        page, paginator = paginate(cases, request)
        return success('Reviews retrieved.', paginated_data(paginator, page, [case_summary(case) for case in page]))

    def post(self, request):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        employee = _employee_in_scope(request.data.get('employee'), request.user)
        if employee is None:
            return error('Choose the employee to review.')
        try:
            case = open_case(employee=employee, actor=request.user, case_type=request.data.get('case_type') or CASE_GENERAL,
                             title=str(request.data.get('title') or ''),
                             due_date=_parse_date(request.data.get('due_date'), 'Due date'),
                             period_start=_parse_date(request.data.get('period_start'), 'Period start'),
                             period_end=_parse_date(request.data.get('period_end'), 'Period end'))
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        return success('Review started.', case_detail(case, request.user), http_status=201)


class ReviewCaseDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        case = _case_or_none(pk)
        if case is not None and case.employee_id == request.user.pk and not is_case_admin(request.user, case):
            decision = getattr(case, 'decision', None)
            if decision is not None and decision.shared_at:  # the employee's own shared result: the decision only
                from ..services_case_results import employee_result
                return success('Review retrieved.', {'viewer': 'employee', 'result': employee_result(case)})
        if case is None or not can_open_case(request.user, case):
            return error('Review not found.', http_status=404)  # same answer either way: never confirm a review exists
        return success('Review retrieved.', case_detail(case, request.user))


class ReviewCaseDecideView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        case = _admin_case(pk, request.user)
        if case is None:
            return error('Review not found.', http_status=404)
        rating = request.data.get('rating')
        # Only the fields an outcome uses; each outcome validates its own (services_case_outcomes / services_case_pay).
        payload = {key: str(request.data[key])[:100] for key in DECISION_FIELDS if request.data.get(key) not in (None, '')}
        try:
            decide_case(case, actor=request.user, rating=int(rating) if str(rating or '').isdigit() else None,
                        note=str(request.data.get('note') or ''),
                        effective_date=_parse_date(request.data.get('effective_date'), 'Effective date'),
                        outcome=str(request.data.get('outcome') or 'recorded'), payload=payload or None)
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        return success('Decision recorded.', case_detail(case, request.user))


class ReviewCaseCloseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        case = _admin_case(pk, request.user)
        if case is None:
            return error('Review not found.', http_status=404)
        try:
            close_case(case, actor=request.user, reason=str(request.data.get('reason') or ''))
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        return success('Review closed.', case_detail(case, request.user))


class ReviewCasePeopleView(APIView):
    """The likely people to ask about this case's employee (the "who next?" list)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        case = _admin_case(pk, request.user)
        if case is None:
            return error('Review not found.', http_status=404)
        return success('Suggested people retrieved.', suggested_people(case.employee))


class ReviewCaseEvidenceView(APIView):
    """What the person did in the review period (sites, assignments, attendance, leave, goals, past reviews). Anyone who may
    open the review sees it; the current pay only Admin."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        from ..services_case_evidence import work_evidence
        case = _case_or_none(pk)
        if case is None or not can_open_case(request.user, case):
            return error('Review not found.', http_status=404)
        return success('Work evidence retrieved.', work_evidence(case, include_pay=is_case_admin(request.user, case)))

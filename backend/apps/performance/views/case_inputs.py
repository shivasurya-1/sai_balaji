"""Review Case input steps: Admin sends a step; the person asked saves a draft and submits."""
import logging
from datetime import date

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.responses import error, success

from ..models_cases import InputRequest, ReviewCase
from ..serializers_cases import case_detail, own_request
from ..services_case_inputs import StepSpec, save_draft, send_steps, submit
from ..services_cases import CaseError, is_review_admin

logger = logging.getLogger(__name__)
MAX_PEOPLE_PER_STEP = 10


def _spec(item: dict) -> StepSpec:
    from .cases import _employee  # the same lookup as "start a review": a user id or an employee code
    if not isinstance(item, dict):
        raise CaseError('Each person to ask must be an object.')
    person = _employee(item.get('person'))
    if person is None:
        raise CaseError('Pick the person to ask.')
    try:
        due = date.fromisoformat(str(item.get('due_date')))
    except ValueError as exc:
        raise CaseError('Pick how long they have to answer.') from exc
    share_ids = item.get('share_ids') or []
    hide_ids = item.get('hide_author_ids') or []
    if not isinstance(share_ids, list) or not isinstance(hide_ids, list):
        raise CaseError('The inputs to show must be a list.')
    return StepSpec(person=person, role=str(item.get('role') or 'other'), due_date=due, share_ids=share_ids,
                    hide_author_ids=hide_ids, questionnaire_id=item.get('questionnaire_id') or None,
                    ask_rating=bool(item.get('ask_rating', True)))


class ReviewCaseStepsView(APIView):
    """POST {"people": [{person, role, due_date, share_ids, hide_author_ids, questionnaire_id, ask_rating}, …]}"""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not is_review_admin(request.user):
            return error('Only Admin can do this.', http_status=403)
        from .cases import _admin_case
        case = _admin_case(pk, request.user)
        if case is None:
            return error('Review not found.', http_status=404)
        people = request.data.get('people')
        if not isinstance(people, list) or not 1 <= len(people) <= MAX_PEOPLE_PER_STEP:
            return error(f'Ask between 1 and {MAX_PEOPLE_PER_STEP} people at a time.')
        try:
            send_steps(case, [_spec(item) for item in people], actor=request.user)
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        return success('Request sent.', case_detail(case, request.user), http_status=201)


def _mine(request, pk):
    step = InputRequest.objects.select_related('case__employee', 'person').filter(pk=pk).first()
    if step is None or step.person_id != request.user.pk:
        return None
    return step


class InputRequestView(APIView):
    """GET the step (its own person only); PUT saves a draft."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        step = _mine(request, pk)
        if step is None:
            return error('Request not found.', http_status=404)
        return success('Request retrieved.', own_request(step))

    def put(self, request, pk):
        step = _mine(request, pk)
        if step is None:
            return error('Request not found.', http_status=404)
        try:
            save_draft(step, request.user, answers=request.data.get('answers'), rating=request.data.get('rating'),
                       comment=str(request.data.get('comment') or ''))
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        return success('Draft saved.', own_request(step))


class InputSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        step = _mine(request, pk)
        if step is None:
            return error('Request not found.', http_status=404)
        try:
            step = submit(step, request.user, answers=request.data.get('answers'), rating=request.data.get('rating'),
                          comment=str(request.data.get('comment') or ''))
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        return success('Thank you, your input was sent.', own_request(step))

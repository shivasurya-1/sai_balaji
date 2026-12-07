"""
Input steps of a Review Case: Admin sends a step (who, which earlier inputs they may see, how long), the person saves a draft
and submits. visible_inputs() is the ONLY place that decides who sees which input:
  - Admin (performance.admin) sees every input;
  - a person asked sees their own steps and exactly the earlier inputs Admin shared with one of their steps;
  - nobody else sees anything.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.performance.models_cases import (
    CASE_OPEN, RATING_LABELS, REQ_SUBMITTED, REQ_WAITING, ROLE_CHOICES, InputRequest, InputShare, InputView, Questionnaire,
    ReviewCase,
)
from apps.performance.services_cases import CaseError, add_event, is_case_admin

logger = logging.getLogger(__name__)

QUESTION_KINDS = {'rating', 'text', 'choice'}
MAX_QUESTIONS = 20


@dataclass
class StepSpec:
    """One person to ask, as sent by Admin's "what next?" card."""
    person: object
    role: str
    due_date: date
    share_ids: list = field(default_factory=list)       # earlier inputs this person may see
    hide_author_ids: list = field(default_factory=list)  # … of which the author's name is hidden
    questionnaire_id: str | None = None
    ask_rating: bool = True


def clean_questions(questions) -> list:
    """Validate a question list (from a questionnaire): known kinds, text present, options for choices."""
    if not isinstance(questions, list) or len(questions) > MAX_QUESTIONS:
        raise CaseError(f'A questionnaire can have up to {MAX_QUESTIONS} questions.')
    cleaned = []
    for index, question in enumerate(questions):
        if not isinstance(question, dict) or not str(question.get('text', '')).strip():
            raise CaseError(f'Question {index + 1} has no text.')
        kind = question.get('kind', 'text')
        if kind not in QUESTION_KINDS:
            raise CaseError(f'Question {index + 1} has an unknown type.')
        options = [str(option).strip() for option in question.get('options', []) if str(option).strip()]
        if kind == 'choice' and len(options) < 2:
            raise CaseError(f'Question {index + 1} needs at least two choices.')
        cleaned.append({'id': str(question.get('id') or f'q{index + 1}'), 'text': str(question['text']).strip()[:300],
                        'kind': kind, 'options': options, 'required': bool(question.get('required', False))})
    return cleaned


def _questions_for(spec: StepSpec) -> list:
    if not spec.questionnaire_id:
        return []
    questionnaire = Questionnaire.objects.filter(pk=spec.questionnaire_id, is_active=True).first()
    if questionnaire is None:
        raise CaseError('That questionnaire is not available.')
    return clean_questions(questionnaire.questions)


def _check_spec(case: ReviewCase, spec: StepSpec) -> None:
    if not getattr(spec.person, 'is_active', False):
        raise CaseError('Pick an active person to ask.')
    if spec.role not in dict(ROLE_CHOICES):
        raise CaseError('Unknown role for the person asked.')
    if spec.due_date < timezone.localdate():
        raise CaseError('The due date cannot be in the past.')
    if case.requests.filter(person=spec.person, status=REQ_WAITING).exists():
        raise CaseError(f'{spec.person.full_name} already has an open request on this review.')
    shareable = set(case.requests.filter(status=REQ_SUBMITTED).values_list('pk', flat=True))
    if any(_uuid(source) not in shareable for source in spec.share_ids):
        raise CaseError('Only inputs already received on this review can be shown.')


def _uuid(value):
    import uuid
    try:
        return uuid.UUID(str(value))
    except ValueError as exc:
        raise CaseError('Unknown input.') from exc


@transaction.atomic
def send_steps(case: ReviewCase, specs: list[StepSpec], *, actor) -> list[InputRequest]:
    """Ask one or more people (in parallel) for their input. Each sees only the inputs listed in their spec."""
    case = ReviewCase.objects.select_for_update().get(pk=case.pk)
    if case.status != CASE_OPEN:
        raise CaseError('This review is no longer open.')
    if not specs:
        raise CaseError('Choose at least one person to ask.')
    if len({spec.person.pk for spec in specs}) != len(specs):
        raise CaseError('The same person is listed twice.')
    for spec in specs:
        _check_spec(case, spec)
    step_no = (case.requests.aggregate(top=Max('step_no'))['top'] or 0) + 1
    created = []
    for spec in specs:
        request = InputRequest.objects.create(case=case, step_no=step_no, person=spec.person, role=spec.role,
                                              questions=_questions_for(spec), ask_rating=spec.ask_rating,
                                              due_date=spec.due_date, sent_by=actor)
        hidden = {str(_uuid(value)) for value in spec.hide_author_ids}
        for source in spec.share_ids:
            InputShare.objects.create(request=request, source_id=_uuid(source), hide_author=str(_uuid(source)) in hidden,
                                      shared_by=actor)
        shown = f', sees {len(spec.share_ids)} earlier input(s)' if spec.share_ids else ''
        add_event(case, actor, 'input_requested',
                  f'Asked {spec.person.full_name} ({dict(ROLE_CHOICES)[spec.role]}), due {spec.due_date:%d %b %Y}{shown}')
        created.append(request)
    from apps.performance.services_case_notify import notify_requested
    transaction.on_commit(lambda: [notify_requested(request) for request in created])
    return created


def _clean_answers(request: InputRequest, answers, rating, *, final: bool) -> tuple[dict, int | None]:
    answers = answers if isinstance(answers, dict) else {}
    cleaned = {}
    for question in request.questions:
        value = answers.get(question['id'])
        if value in (None, ''):
            if final and question.get('required'):
                raise CaseError(f'Please answer: {question["text"]}')
            continue
        if question['kind'] == 'rating' and value not in RATING_LABELS and str(value) not in {str(k) for k in RATING_LABELS}:
            raise CaseError(f'Pick a rating from 1 to 5 for: {question["text"]}')
        if question['kind'] == 'choice' and value not in question.get('options', []):
            raise CaseError(f'Pick one of the choices for: {question["text"]}')
        cleaned[question['id']] = int(value) if question['kind'] == 'rating' else str(value)[:4000]
    if rating not in (None, ''):
        rating = int(rating) if str(rating).isdigit() else rating
        if rating not in RATING_LABELS:
            raise CaseError('The overall rating must be between 1 and 5.')
    else:
        rating = None
    return cleaned, rating


def _own_waiting(request: InputRequest, user) -> InputRequest:
    if request.person_id != user.pk:
        raise CaseError('This request is not yours.', http_status=403)
    if request.status != REQ_WAITING or request.case.status != CASE_OPEN:
        raise CaseError('This request is closed.')
    return request


def save_draft(request: InputRequest, user, *, answers, rating, comment: str) -> InputRequest:
    _own_waiting(request, user)
    request.answers, request.rating = _clean_answers(request, answers, rating, final=False)
    request.comment = (comment or '')[:8000]
    request.save(update_fields=['answers', 'rating', 'comment', 'updated_at'])
    return request


@transaction.atomic
def submit(request: InputRequest, user, *, answers, rating, comment: str) -> InputRequest:
    request = InputRequest.objects.select_for_update().select_related('case').get(pk=request.pk)
    _own_waiting(request, user)
    request.answers, request.rating = _clean_answers(request, answers, rating, final=True)
    request.comment = (comment or '')[:8000]
    if not request.answers and request.rating is None and not request.comment.strip():
        raise CaseError('Add a rating, an answer or a comment before sending.')
    request.status = REQ_SUBMITTED
    request.submitted_at = timezone.now()
    request.save(update_fields=['answers', 'rating', 'comment', 'status', 'submitted_at', 'updated_at'])
    add_event(request.case, user, 'input_submitted', f'{user.full_name} sent their input')
    from apps.performance.services_case_notify import notify_submitted
    transaction.on_commit(lambda: notify_submitted(request))
    return request


# ── Visibility: the one place ───────────────────────────────────────────────
def can_open_case(user, case: ReviewCase) -> bool:
    return is_case_admin(user, case) or case.requests.filter(person=user).exclude(status='cancelled').exists()


def visible_inputs(user, case: ReviewCase) -> list[tuple[InputRequest, bool]]:
    """(submitted input, hide_author) pairs `user` may read on `case`, other than their own requests. Logs each view."""
    submitted = case.requests.filter(status=REQ_SUBMITTED).select_related('person')
    if is_case_admin(user, case):
        pairs = [(request, False) for request in submitted]
    else:
        shares = InputShare.objects.filter(request__case=case, request__person=user, source__status=REQ_SUBMITTED)
        hidden: dict = {}
        for share in shares:  # shown to the same person by two steps: the name stays hidden only if hidden both times
            hidden[share.source_id] = hidden.get(share.source_id, True) and share.hide_author
        pairs = [(request, hidden[request.pk]) for request in submitted if request.pk in hidden]
    pairs = [(request, hide) for request, hide in pairs if request.person_id != user.pk]
    InputView.objects.bulk_create([InputView(source=request, viewer=user) for request, _hide in pairs])
    return pairs

"""Settings › Reviews (Admin only): automation timings, and the questionnaires Admin can attach to an input step."""
import logging

from django.db import IntegrityError
from django.utils.dateparse import parse_date
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.responses import error, success

from ..models_cases import Questionnaire
from ..models_cycles import ReviewSettings
from ..services_case_inputs import clean_questions
from ..services_cases import CaseError, is_review_admin
from .cases import DENIED

logger = logging.getLogger(__name__)
LIMITS = {'probation_alert_days': (1, 60), 'reminder_every_days': (1, 30)}


def _settings_data(row: ReviewSettings) -> dict:
    return {'probation_alert_days': row.probation_alert_days, 'reminder_every_days': row.reminder_every_days,
            'reminders_enabled': row.reminders_enabled, 'probation_reviews_from': row.probation_reviews_from.isoformat()}


def _parse_start(raw):
    """A real calendar date, or None ("2026-02-31" and empty values included)."""
    try:
        return parse_date(str(raw or ''))
    except ValueError:
        return None


class ReviewSettingsView(APIView):
    """GET / PUT the review automation timings."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        return success('Review settings retrieved.', _settings_data(ReviewSettings.current()))

    def put(self, request):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        row = ReviewSettings.current()
        for field, (low, high) in LIMITS.items():
            if field in request.data:
                try:
                    value = int(request.data[field])
                except (TypeError, ValueError):
                    return error(f'{field.replace("_", " ").capitalize()} must be a whole number.')
                if not low <= value <= high:
                    return error(f'{field.replace("_", " ").capitalize()} must be between {low} and {high}.')
                setattr(row, field, value)
        if 'probation_reviews_from' in request.data:
            start = _parse_start(request.data['probation_reviews_from'])
            if start is None:
                return error('Enter the joining date probation reviews start from.')
            row.probation_reviews_from = start
        if 'reminders_enabled' in request.data:
            row.reminders_enabled = bool(request.data['reminders_enabled'])
        row.save()
        logger.info('Review settings changed by %s: %s', request.user.email, _settings_data(row))
        return success('Review settings saved.', _settings_data(row))


def _questionnaire_fields(data) -> tuple[str, str, list]:
    name = str(data.get('name') or '').strip()[:120]
    if not name:
        raise CaseError('Give the questionnaire a name.')
    questions = clean_questions(data.get('questions') or [])
    if not questions:
        raise CaseError('Add at least one question.')
    return name, str(data.get('description') or '').strip()[:300], questions


class QuestionnaireCreateView(APIView):
    """POST — a new questionnaire."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        try:
            name, description, questions = _questionnaire_fields(request.data)
            item = Questionnaire.objects.create(name=name, description=description, questions=questions)
        except CaseError as exc:
            return error(exc.message)
        except IntegrityError:
            return error('A questionnaire with this name already exists.')
        return success('Questionnaire saved.', {'id': str(item.pk)}, http_status=201)


class QuestionnaireDetailView(APIView):
    """PUT — change one; DELETE — retire it (kept for reviews that already used it)."""
    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        item = Questionnaire.objects.filter(pk=pk, is_active=True).first()
        if item is None:
            return error('Questionnaire not found.', http_status=404)
        try:
            item.name, item.description, item.questions = _questionnaire_fields(request.data)
            item.save()
        except CaseError as exc:
            return error(exc.message)
        except IntegrityError:
            return error('A questionnaire with this name already exists.')
        return success('Questionnaire saved.', {'id': str(item.pk)})

    def delete(self, request, pk):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        updated = Questionnaire.objects.filter(pk=pk, is_active=True).update(is_active=False)
        return success('Questionnaire retired.') if updated else error('Questionnaire not found.', http_status=404)

"""
Review Case payloads, by who is looking. Admin gets the whole case; a person asked gets their own step(s) and only the inputs
Admin shared with them (services_case_inputs.visible_inputs). Fields are listed explicitly; nothing is passed through whole.
"""
from __future__ import annotations

from apps.performance.models_cases import (
    CASE_OPEN, CASE_PROBATION, CASE_TYPE_CHOICES, OUTCOME_CHOICES, RATING_LABELS, REQ_WAITING, ROLE_CHOICES,
)
from apps.performance.services_case_inputs import visible_inputs
from apps.performance.services_cases import is_case_admin

ROLE_LABELS = dict(ROLE_CHOICES)
TYPE_LABELS = dict(CASE_TYPE_CHOICES)
OUTCOME_LABELS = dict(OUTCOME_CHOICES)


def _person(user) -> dict:
    return {'id': str(user.pk), 'name': user.full_name, 'employee_id': user.employee_id, 'designation': user.designation or '',
            'branch': user.branch or '', 'department': user.department or ''}


def _date(value) -> str | None:
    return value.isoformat() if value else None


def case_summary(case) -> dict:
    requests = list(case.requests.all())
    return {
        'id': str(case.pk), 'number': case.number, 'case_type': case.case_type, 'type_label': TYPE_LABELS[case.case_type],
        'title': case.title, 'status': case.status, 'due_date': _date(case.due_date), 'created_at': case.created_at.isoformat(),
        'employee': _person(case.employee),
        'opened_by': case.opened_by.full_name if case.opened_by else 'The system',
        'waiting': sum(1 for request in requests if request.status == REQ_WAITING),
        'received': sum(1 for request in requests if request.status == 'submitted'),
        'needs_next_step': case.status == CASE_OPEN and not any(request.status == REQ_WAITING for request in requests),
    }


def _answers_with_text(request) -> list[dict]:
    return [{'question': question['text'], 'kind': question['kind'], 'answer': request.answers.get(question['id'])}
            for question in request.questions if request.answers.get(question['id']) not in (None, '')]


def _input(request, hide_author: bool) -> dict:
    return {
        'id': str(request.pk), 'step_no': request.step_no,
        'author': 'Name hidden' if hide_author else request.person.full_name,
        'role_label': ROLE_LABELS[request.role] if not hide_author else 'Hidden',
        'rating': request.rating, 'rating_label': RATING_LABELS.get(request.rating, ''),
        'answers': _answers_with_text(request), 'comment': request.comment,
        'submitted_at': request.submitted_at.isoformat() if request.submitted_at else None,
    }


def own_request(request) -> dict:
    """The step as its own person sees it: the questions, their draft or sent answers."""
    return {
        'id': str(request.pk), 'step_no': request.step_no, 'role_label': ROLE_LABELS[request.role],
        'questions': request.questions, 'ask_rating': request.ask_rating, 'due_date': _date(request.due_date),
        'status': request.status, 'answers': request.answers, 'rating': request.rating, 'comment': request.comment,
        'submitted_at': request.submitted_at.isoformat() if request.submitted_at else None,
        'is_about_self': request.person_id == request.case.employee_id,
    }


def _step_for_admin(request) -> dict:
    return {
        'id': str(request.pk), 'step_no': request.step_no, 'person': _person(request.person),
        'role_label': ROLE_LABELS[request.role], 'status': request.status, 'due_date': _date(request.due_date),
        'submitted_at': request.submitted_at.isoformat() if request.submitted_at else None,
        'shown': [{'source_id': str(share.source_id), 'hide_author': share.hide_author} for share in request.shares_received.all()],
        'question_count': len(request.questions),
    }


def _decision(case) -> dict | None:
    decision = getattr(case, 'decision', None)
    if decision is None:
        return None
    payload = decision.payload or {}
    return {'outcome': decision.outcome, 'outcome_label': OUTCOME_LABELS.get(decision.outcome, ''),
            'separation_id': payload.get('separation_id'), 'rating': decision.rating, 'rating_label': RATING_LABELS.get(decision.rating, ''),
            'note': decision.note, 'effective_date': _date(decision.effective_date),
            'decided_by': decision.decided_by.full_name if decision.decided_by else '', 'decided_at': decision.decided_at.isoformat(),
            'pay': _pay_outcome(payload),
            'shared_at': decision.shared_at.isoformat() if decision.shared_at else None,
            'acknowledged_at': decision.acknowledged_at.isoformat() if decision.acknowledged_at else None}


def _pay_outcome(payload: dict) -> dict | None:
    """A pay change or promotion: what Admin decided, where its approval stands, and the arrears booked once applied."""
    action_id = payload.get('action_request_id')
    if not action_id:
        return None
    from apps.accounts.models_personnel_action import PersonnelActionRequest as PAR
    action = PAR.objects.filter(pk=action_id).first()
    pending = next((step['label'] for step in (action.steps if action else []) if step.get('status') == 'pending'), '')
    return {
        'action_request_id': action_id, 'status': action.status if action else 'missing',
        'status_label': action.get_status_display() if action else 'Not found', 'waiting_for': pending if action and action.status == PAR.STATUS_PENDING else '',
        'annual_ctc': payload.get('annual_ctc'), 'previous_ctc': payload.get('previous_ctc'), 'reason': payload.get('reason'),
        'position_title': payload.get('position_title'), 'arrears_preview': payload.get('arrears_preview'),
        'arrears_applied': payload.get('arrears_applied'), 'arrears_adjustment_id': payload.get('arrears_adjustment_id'),
    }


def _probation_facts(case) -> dict:
    from apps.performance.services_case_outcomes import current_probation_end
    from apps.performance.services_case_probation import extensions_of
    end = current_probation_end(case.employee)
    return {'end': _date(end), 'extensions': extensions_of(case.employee),
            'employment_status': case.employee.employment_status, 'joined': _date(case.employee.date_of_joining)}


def case_detail(case, user) -> dict:
    """The case page payload for `user` (who must be allowed to open it; the view checks)."""
    data = case_summary(case)
    data['rating_labels'] = {str(key): label for key, label in RATING_LABELS.items()}
    data['inputs'] = [_input(request, hide) for request, hide in visible_inputs(user, case)]
    if is_case_admin(user, case):
        requests = case.requests.select_related('person').prefetch_related('shares_received')
        data.update({
            'viewer': 'admin',
            'steps': [_step_for_admin(request) for request in requests],
            'decision': _decision(case),
            'events': [{'kind': event.kind, 'text': event.text, 'at': event.created_at.isoformat()}
                       for event in case.events.all()],
            'period': {'start': _date(case.period_start), 'end': _date(case.period_end)},
            'close_reason': case.close_reason,
        })
        if case.case_type == CASE_PROBATION:
            data['probation'] = _probation_facts(case)
    else:
        mine = case.requests.filter(person=user).exclude(status='cancelled').select_related('case')
        for admin_only in ('waiting', 'received', 'needs_next_step'):  # would reveal that others were asked
            data.pop(admin_only)
        data.update({'viewer': 'participant', 'my_steps': [own_request(request) for request in mine]})
    return data

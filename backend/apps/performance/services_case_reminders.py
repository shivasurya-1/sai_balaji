"""
Phase 10: automatic reminders, run by the daily review job (tasks.run_review_automation) or "Run checks now".
  - A person asked for input: reminded the day before it is due, on the day, and then every N days while overdue
    (N = Settings › Reviews › reminder_every_days). Never for a paused cycle, never more than once a day.
  - Admin: an open probation review past its due date is flagged again every N days (nobody is ever confirmed automatically).
Switched off as a whole with ReviewSettings.reminders_enabled.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta

from django.utils import timezone

from apps.performance.models_cases import CASE_OPEN, CASE_PROBATION, REQ_WAITING, CaseEvent, InputRequest, ReviewCase
from apps.performance.models_cycles import CYCLE_PAUSED, ReviewSettings

logger = logging.getLogger(__name__)


def _input_due_for_reminder(request: InputRequest, today: date, every: int) -> bool:
    last = timezone.localdate(request.reminded_at) if request.reminded_at else None
    if last == today:
        return False
    days_left = (request.due_date - today).days
    if days_left in (0, 1):
        return True
    return days_left < 0 and (last is None or (today - last).days >= every)


def remind_inputs(today: date, every: int) -> int:
    from apps.performance.services_case_notify import TYPE_REQUEST, _notify
    waiting = (InputRequest.objects.filter(status=REQ_WAITING, case__status=CASE_OPEN, due_date__lte=today + timedelta(days=1))
               .exclude(case__cycle__status=CYCLE_PAUSED).select_related('case', 'person'))
    sent = 0
    for request in waiting:
        if not _input_due_for_reminder(request, today, every):
            continue
        days_left = (request.due_date - today).days
        when = 'tomorrow' if days_left == 1 else 'today' if days_left == 0 else f'{-days_left} day(s) ago'
        _notify(request.person, 'Reminder: your input is requested', f'Your view on a review was due {when}.', TYPE_REQUEST,
                request.case)
        request.reminded_at = timezone.now()
        request.save(update_fields=['reminded_at', 'updated_at'])
        sent += 1
    return sent


def remind_admin_overdue_probation(today: date, every: int) -> int:
    from apps.performance.services_case_notify import TYPE_UPDATE, _notify
    from apps.performance.services_case_probation import review_admins, reviews_from
    overdue = ReviewCase.objects.filter(case_type=CASE_PROBATION, status=CASE_OPEN, due_date__lt=today,
                                         employee__date_of_joining__gte=reviews_from()).select_related('employee')
    admins = None
    flagged = 0
    for case in overdue:
        last = CaseEvent.objects.filter(case=case, kind='reminder').order_by('-created_at').values_list('created_at', flat=True).first()
        if last and (today - timezone.localdate(last)).days < every:
            continue
        admins = admins if admins is not None else review_admins()
        for admin in admins:
            _notify(admin, 'Probation decision overdue', f'{case.employee.full_name}: probation review {case.number} is past its '
                    'due date and still undecided.', TYPE_UPDATE, case)
        CaseEvent.objects.create(case=case, actor=None, kind='reminder', text='Overdue: Admin reminded')
        flagged += 1
    return flagged


def run_reminders(today: date | None = None) -> dict:
    settings_row = ReviewSettings.current()
    if not settings_row.reminders_enabled:
        return {'inputs': 0, 'probation': 0}
    today = today or timezone.localdate()
    every = max(1, settings_row.reminder_every_days)
    result = {'inputs': remind_inputs(today, every), 'probation': remind_admin_overdue_probation(today, every)}
    logger.info('Review reminders: %s', result)
    return result

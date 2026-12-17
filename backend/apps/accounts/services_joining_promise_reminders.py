"""
Reminders for promises made at joining: HR and Admin are told when a promise comes within JOINING_PROMISE_REMINDER_DAYS (10) of
its date, and once more on the day itself if nobody has dealt with it.

Run daily. Each reminder is marked on the promise under a row lock, so running the task twice, or catching up after the scheduler
was down, never sends one twice and never misses one.
"""
from __future__ import annotations

import datetime
import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import JoiningPromise, User
from apps.accounts.services_joining_promises import (
    VIEW_PERMISSION, due_date_for, employees_visible_to, needing_attention, open_promises,
)
from core.access import users_with_permission

logger = logging.getLogger(__name__)

# What the notification bell links to (lib/notificationRoutes.ts): the list of promises that are due.
NOTIFICATION_REFERENCE = 'joining-promises'


def follow_joining_dates() -> int:
    """A joining date corrected after hiring moves the promises counted from it, unless HR set their date by hand."""
    moved = 0
    for promise in open_promises(JoiningPromise.objects.filter(is_date_moved=False)).select_related('employee'):
        joined_on = promise.employee.date_of_joining
        if joined_on is None or promise.due_date == due_date_for(joined_on, promise.months):
            continue
        # Matched on the state just read, so a decision HR makes at this moment is not overwritten.
        moved += JoiningPromise.objects.filter(pk=promise.pk, is_date_moved=False, status=JoiningPromise.STATUS_OPEN).update(
            due_date=due_date_for(joined_on, promise.months), early_reminder_on=None, due_reminder_on=None, updated_at=timezone.now(),
        )
    return moved


def _recipients(employee: User) -> list[User]:
    people = User.objects.filter(users_with_permission(VIEW_PERMISSION) | Q(is_superuser=True), is_active=True).distinct()
    return [person for person in people if User.objects.filter(employees_visible_to(person), pk=employee.pk).exists()]


def _text(promise: JoiningPromise, today: datetime.date) -> tuple[str, str]:
    """Who, what kind and when. What exactly was promised stays in the list, which checks who is looking."""
    name = promise.employee.full_name or promise.employee.employee_id
    days_left = (promise.due_date - today).days
    if days_left > 0:
        when = f'is due in {days_left} day{"" if days_left == 1 else "s"}, on {promise.due_date:%d %b %Y}'
    elif days_left == 0:
        when = 'is due today'
    else:
        when = f'was due on {promise.due_date:%d %b %Y}'
    return (
        f'Promise made at joining: {name}',
        f'{promise.get_kind_display()} promised to {name} ({promise.employee.employee_id}) {when}. Review it and record what you decide.',
    )


def _remind(promise_id, today: datetime.date) -> int:
    """Sends whichever reminder this promise is waiting for. Returns how many people were told."""
    from apps.notifications.models import Notification
    from apps.notifications.signals import _push_live

    with transaction.atomic():
        promise = (
            needing_attention(JoiningPromise.objects.filter(pk=promise_id), today)
            .select_for_update(of=('self',)).select_related('employee').first()
        )
        if promise is None:
            return 0
        is_due = promise.due_date <= today
        if promise.due_reminder_on or (promise.early_reminder_on and not is_due):
            return 0
        recipients = _recipients(promise.employee)
        if not recipients:
            logger.warning('Nobody can be reminded about joining promise %s: no one with %s covers the employee', promise.pk, VIEW_PERMISSION)
            return 0
        title, message = _text(promise, today)
        notifications = [
            Notification.objects.create(
                user=person, title=title, message=message, notification_type='system', module='system', reference_id=NOTIFICATION_REFERENCE,
            ) for person in recipients
        ]
        promise.early_reminder_on = promise.early_reminder_on or today
        if is_due:
            promise.due_reminder_on = today
        promise.save(update_fields=['early_reminder_on', 'due_reminder_on', 'updated_at'])
    for notification in notifications:
        _push_live(notification)
    return len(notifications)


def send_reminders(as_of: datetime.date | None = None) -> dict:
    today = as_of or timezone.localdate()
    result = {'dates_followed': follow_joining_dates(), 'promises': 0, 'sent': 0, 'failed': 0}
    waiting = needing_attention(JoiningPromise.objects.filter(due_reminder_on__isnull=True), today)
    for promise_id in list(waiting.values_list('pk', flat=True)):
        try:
            sent = _remind(promise_id, today)
        except Exception:  # noqa: BLE001 - one promise's problem must not stop the others' reminders
            logger.exception('Reminder failed for joining promise %s', promise_id)
            result['failed'] += 1
            continue
        result['sent'] += sent
        result['promises'] += bool(sent)
    return result

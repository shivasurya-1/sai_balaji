"""
Promises made to a person at joining (a pay rise after 6 months, a change of work location ...): recording them, who may see
them, and what HR decides when they fall due. The reminders are in services_joining_promise_reminders.

Only people who may edit employees, and only for employees in their own scope, see a promise. Nobody sees one made to themselves
(except a superuser, who sees everything).
"""
from __future__ import annotations

import datetime

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.accounts.models import AuditLog, JoiningPromise, User
from core.access import SCOPE_DEFAULT, branch_scope_q, can_manage_team, data_scope, is_full_access, sees_all_branches

VIEW_PERMISSION = 'employees.edit'

DECISION_KEPT = 'kept'
DECISION_MOVED = 'moved'
DECISION_DROPPED = 'dropped'
DECISIONS = (DECISION_KEPT, DECISION_MOVED, DECISION_DROPPED)

_KINDS = dict(JoiningPromise.KIND_CHOICES)


class JoiningPromiseError(Exception):
    """A promise that cannot be saved, with a message fit to show the user."""


def due_date_for(joined_on: datetime.date, months: int) -> datetime.date:
    """Six months after 31 August is 28 February: a month with fewer days ends on its last day."""
    return joined_on + relativedelta(months=months)


def clean_promise(data: dict) -> dict:
    """kind, details and months, checked. Raises JoiningPromiseError saying what to correct."""
    kind = str(data.get('kind') or '').strip()
    details = str(data.get('details') or '').strip()
    raw_months = str(data.get('months') or '').strip()
    if kind not in _KINDS:
        raise JoiningPromiseError('Choose what kind of promise it is.')
    name = _KINDS[kind]
    if not details:
        raise JoiningPromiseError(f'{name}: write what was promised.')
    if len(details) > JoiningPromise.MAX_TEXT_LENGTH:
        raise JoiningPromiseError(f'{name}: keep what was promised under {JoiningPromise.MAX_TEXT_LENGTH} characters.')
    is_number = raw_months.isascii() and raw_months.isdigit() and len(raw_months) <= 3
    if not is_number or not JoiningPromise.MIN_MONTHS <= int(raw_months) <= JoiningPromise.MAX_MONTHS:
        raise JoiningPromiseError(
            f'{name}: enter after how many months it is due, from {JoiningPromise.MIN_MONTHS} to {JoiningPromise.MAX_MONTHS}.')
    return {'kind': kind, 'details': details, 'months': int(raw_months)}


def _started_entries(draft: dict) -> list[dict]:
    """The promises in a hire draft HR has actually begun to fill in: an untouched card is not a promise."""
    entries = draft.get('joining_promises')
    entries = entries if isinstance(entries, list) else []
    return [
        entry for entry in entries
        if isinstance(entry, dict) and any(str(entry.get(field) or '').strip() for field in ('kind', 'details', 'months'))
    ]


def draft_promise_problems(draft: dict) -> list[str]:
    problems = []
    for entry in _started_entries(draft):
        try:
            clean_promise(entry)
        except JoiningPromiseError as exc:
            problems.append(f'the promises made at joining ({str(exc).rstrip(".")})')
    return problems


def create_from_draft(employee: User, draft: dict, recorded_by: User | None) -> None:
    for entry in _started_entries(draft):
        record_promise(employee, entry, recorded_by)


def record_promise(employee: User, data: dict, recorded_by: User | None, ip_address: str | None = None) -> JoiningPromise:
    cleaned = clean_promise(data)
    if employee.date_of_joining is None:
        raise JoiningPromiseError('This employee has no joining date, so the due date cannot be worked out. Add the joining date first.')
    with transaction.atomic():
        promise = JoiningPromise.objects.create(
            employee=employee, created_by=recorded_by, due_date=due_date_for(employee.date_of_joining, cleaned['months']), **cleaned,
        )
        _audit(promise, recorded_by, 'joining_promise_recorded', {'months': promise.months}, ip_address)
    return promise


def _audit(promise: JoiningPromise, actor: User | None, action: str, changes: dict, ip_address: str | None) -> None:
    """The log says a promise was recorded or decided, never what was promised. It is filed under the promise, not the employee:
    the employee can read the log entries filed under their own record."""
    AuditLog.objects.create(
        user=actor, action=action, module='accounts', object_id=str(promise.pk), branch=promise.employee.branch,
        changes={'employee_id': promise.employee.employee_id, 'kind': promise.kind, 'due_date': promise.due_date.isoformat(), **changes},
        ip_address=ip_address,
    )


# -- Who sees what -------------------------------------------------------------

def employees_visible_to(actor: User, prefix: str = '') -> Q:
    """The employees whose promises `actor` may handle, as the Employee Directory scopes them, minus themselves."""
    if is_full_access(actor):
        return Q()
    not_self = ~Q(**{f'{prefix}pk': actor.pk})
    if sees_all_branches(actor):
        return not_self
    if can_manage_team(actor) and data_scope(actor) == SCOPE_DEFAULT:
        return not_self & Q(**{f'{prefix}reporting_manager': actor})
    return not_self & branch_scope_q(actor, f'{prefix}branch')


def promises_visible_to(actor: User) -> QuerySet[JoiningPromise]:
    return JoiningPromise.objects.filter(employees_visible_to(actor, 'employee__')).select_related('employee', 'created_by', 'closed_by')


def due_soon_until(today: datetime.date) -> datetime.date:
    return today + datetime.timedelta(days=settings.JOINING_PROMISE_REMINDER_DAYS)


def open_promises(promises: QuerySet[JoiningPromise]) -> QuerySet[JoiningPromise]:
    """Still to be decided, for people who still work here."""
    return promises.filter(status=JoiningPromise.STATUS_OPEN, employee__is_active=True)


def needing_attention(promises: QuerySet[JoiningPromise], today: datetime.date | None = None) -> QuerySet[JoiningPromise]:
    """Open and due within the reminder period, or already overdue."""
    return open_promises(promises).filter(due_date__lte=due_soon_until(today or timezone.localdate()))


# -- Deciding ------------------------------------------------------------------

def decide(promise: JoiningPromise, actor: User, decision: str, *, note: str, new_date: datetime.date | None,
           ip_address: str | None = None) -> JoiningPromise:
    """Done, moved to a later date, or not going ahead. Nothing else is changed: a pay rise is still made on the pay screens."""
    with transaction.atomic():
        promise = JoiningPromise.objects.select_for_update(of=('self',)).select_related('employee').get(pk=promise.pk)
        if promise.status != JoiningPromise.STATUS_OPEN:
            raise JoiningPromiseError('This promise was already closed. Refresh the list to see who closed it.')
        changes: dict = {'decision': decision}
        if decision == DECISION_MOVED:
            _move(promise, new_date, changes)
        else:
            if decision == DECISION_DROPPED and not note:
                raise JoiningPromiseError('Write why it is not going ahead.')
            promise.status = JoiningPromise.STATUS_KEPT if decision == DECISION_KEPT else JoiningPromise.STATUS_DROPPED
            promise.closed_by, promise.closed_at = actor, timezone.now()
        if note:
            promise.note = note
        promise.save()
        _audit(promise, actor, 'joining_promise_decided', changes, ip_address)
    return promise


def _move(promise: JoiningPromise, new_date: datetime.date | None, changes: dict) -> None:
    if new_date is None:
        raise JoiningPromiseError('Choose the new date.')
    if new_date <= timezone.localdate():
        raise JoiningPromiseError('The new date must be after today.')
    if new_date == promise.due_date:
        raise JoiningPromiseError('That is already the due date. Choose a different one.')
    changes['previous_due_date'] = promise.due_date.isoformat()
    promise.due_date, promise.is_date_moved = new_date, True
    promise.early_reminder_on = promise.due_reminder_on = None

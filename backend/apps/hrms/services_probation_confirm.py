"""Automatic confirmation after probation (Sai Balaji, 17 Dec 2026: no manual confirmation).

The day after an employee's probation ends (services_leave_rules.probation_end: joining date + the Leave Rules probation
days, or the date Admin extended it to), the daily task flips `User.employment_status` from probation to confirmed, writes
an AuditLog entry with no user (the system did it) and tells Head Office HR. Switched by
LeaveRuleSettings.auto_confirm_after_probation; while it is on, the manual Confirmation actions are refused."""
from __future__ import annotations

import logging
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from apps.hrms.services_leave_rules import probation_end, rules

logger = logging.getLogger(__name__)

AUDIT_ACTION = 'employee_auto_confirmed'
# Head Office HR are the people who maintain the leave rules (probation days live there) with a company-wide view.
HO_HR_PERMISSION = 'leave_rules.manage'
MANUAL_CONFIRMATION_OFF = ('Confirmation is automatic: an employee is confirmed the day after probation ends '
                           '(Settings > Leave rules).')


def is_automatic() -> bool:
    """True while confirmation happens only through the daily job (manual Confirmation actions are then refused)."""
    return rules().auto_confirm_after_probation


def _head_office_hr():
    from apps.accounts.models import User
    from core.access import sees_all_branches, users_with_permission

    people = User.objects.filter(users_with_permission(HO_HR_PERMISSION), is_active=True).distinct()
    return [person for person in people if sees_all_branches(person)]


def _notify_head_office(confirmed: list) -> None:
    from apps.notifications.signals import _notify

    if not confirmed:
        return
    names = ', '.join(f'{employee.full_name} ({employee.employee_id})' for employee in confirmed[:20])
    more = f' and {len(confirmed) - 20} more' if len(confirmed) > 20 else ''
    for recipient in _head_office_hr():
        _notify(recipient, 'Employees confirmed after probation',
                f'Probation ended, so these employees are now confirmed: {names}{more}.',
                'employee_confirmed', 'confirmation', '')


def _confirm_one(employee, confirmed_on: date) -> bool:
    """Confirm one employee from `confirmed_on`. False when someone else already changed their status (safe to re-run)."""
    from apps.accounts.models import AuditLog, User

    with transaction.atomic():
        changed = User.objects.filter(pk=employee.pk, employment_status=User.EMPLOYMENT_STATUS_PROBATION).update(
            employment_status=User.EMPLOYMENT_STATUS_CONFIRMED, confirmation_date=confirmed_on, updated_at=timezone.now(),
        )
        if not changed:
            return False
        AuditLog.objects.create(
            user=None, action=AUDIT_ACTION, module='employees', object_id=str(employee.pk), branch=employee.branch or '',
            changes={'employee_id': employee.employee_id, 'employment_status': {'from': 'probation', 'to': 'confirmed'},
                     'confirmation_date': confirmed_on.isoformat(), 'actor': 'system'},
        )
    return True


def confirm_after_probation(today: date | None = None) -> dict:
    """Confirm every active employee on probation whose probation ended before `today`. Idempotent."""
    from apps.accounts.models import User

    settings_row = rules()
    if not settings_row.auto_confirm_after_probation:
        return {'confirmed': 0, 'skipped': 'automatic confirmation is switched off'}
    today = today or timezone.localdate()
    candidates = (User.objects.filter(is_active=True, employment_status=User.EMPLOYMENT_STATUS_PROBATION,
                                      date_of_joining__isnull=False).exclude(employee_id=''))
    confirmed = []
    for employee in candidates:
        last_day = probation_end(employee, settings_row)
        if last_day is None or last_day >= today:
            continue
        if _confirm_one(employee, last_day + timedelta(days=1)):
            confirmed.append(employee)
    _notify_head_office(confirmed)
    logger.info('Automatic confirmation after probation: %s employee(s) confirmed', len(confirmed))
    return {'confirmed': len(confirmed)}

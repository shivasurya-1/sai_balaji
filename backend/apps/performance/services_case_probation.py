"""
Probation reviews: the daily rule that opens a probation review a week before a probation ends and alerts Admin (decision of
3 Dec 2026: Admin is alerted, Admin decides), plus the probation pipeline Admin sees on the Reviews page.

Sai Balaji (17 Dec 2026): confirmation is automatic the day after probation ends (hrms.services_probation_confirm), so a
review is only for extending probation or not confirming before that day. Only people who joined on or after
ReviewSettings.probation_reviews_from are reviewed.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta

from django.db.models import Q
from django.utils import timezone

from apps.performance.models_cases import CASE_OPEN, CASE_PROBATION, OUTCOME_EXTEND, CaseDecision, ReviewCase
from apps.performance.services_case_outcomes import current_probation_end
from apps.performance.services_cases import CaseError, open_case

logger = logging.getLogger(__name__)

ALERT_DAYS_BEFORE = 7  # default; Admin changes it in Settings › Reviews (ReviewSettings.probation_alert_days)


def alert_days() -> int:
    from apps.performance.models_cycles import ReviewSettings
    return ReviewSettings.current().probation_alert_days


def review_admins() -> list:
    """Everyone who may run reviews today: active superusers and the current holders of a seat carrying performance.admin."""
    from apps.accounts.models import Placement, User
    today = timezone.localdate()
    holder_ids = (Placement.objects
                  .filter(position__position_permissions__permission__codename='performance.admin', effective_from__lte=today)
                  .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=today)).values_list('employee_id', flat=True))
    return list(User.objects.filter(is_active=True).filter(Q(is_superuser=True) | Q(pk__in=holder_ids)).distinct())


def reviews_from() -> date:
    """The earliest joining date that gets a probation review."""
    from apps.performance.models_cycles import ReviewSettings
    return ReviewSettings.current().probation_reviews_from


def _on_probation():
    from apps.accounts.models import User
    return User.objects.filter(is_active=True, employment_status=User.EMPLOYMENT_STATUS_PROBATION,
                               date_of_joining__gte=reviews_from()).exclude(employee_id='')


def extensions_of(employee) -> int:
    return CaseDecision.objects.filter(case__employee=employee, case__case_type=CASE_PROBATION, outcome=OUTCOME_EXTEND).count()


def open_probation_case(employee, *, actor=None, reason: str = '') -> ReviewCase:
    """Open the probation review of `employee` (on Admin's click, or by the daily rule when `actor` is None)."""
    from apps.accounts.models import User
    if employee.employment_status != User.EMPLOYMENT_STATUS_PROBATION:
        raise CaseError(f'{employee.full_name} is not on probation.')
    end = current_probation_end(employee)
    if end is None:
        raise CaseError(f'{employee.full_name} has no joining date, so the probation end is unknown.')
    start = reviews_from()
    if employee.date_of_joining is None or employee.date_of_joining < start:
        raise CaseError(f'{employee.full_name} joined before {start:%d %b %Y}. Probation reviews are only for people who joined on or '
                        'after that date (Settings > Reviews).')
    count = extensions_of(employee)
    title = f'Probation review — {employee.full_name}' + (f' (after extension {count})' if count else '')
    # Due on the probation end; if that has already passed, due today (never a deadline in the past).
    case = open_case(employee=employee, actor=actor, case_type=CASE_PROBATION, title=title,
                     due_date=max(end, timezone.localdate()),
                     period_start=employee.date_of_joining, period_end=end,
                     reason=reason or f'Probation ends on {end:%d %b %Y}')
    from apps.performance.services_case_notify import notify_probation_opened
    notify_probation_opened(case, review_admins())
    return case


def run_probation_rule(today: date | None = None) -> dict:
    """Daily: open a probation review for everyone whose probation ends within the next week and has no open one yet.
    Safe to run again (one open review per person). Ends already past are not opened here; they show as overdue."""
    today = today or timezone.localdate()
    window_end = today + timedelta(days=alert_days())
    opened, skipped = [], 0
    from apps.hrms.services_leave_rules import rules
    settings_row = rules()
    has_open = set(ReviewCase.objects.filter(case_type=CASE_PROBATION, status=CASE_OPEN).values_list('employee_id', flat=True))
    for employee in _on_probation():
        end = current_probation_end(employee, settings_row)
        if end is None or not (today <= end <= window_end) or employee.pk in has_open:
            continue
        try:
            opened.append(open_probation_case(employee, reason=f'Opened automatically: probation ends on {end:%d %b %Y}').number)
        except CaseError as exc:
            skipped += 1
            logger.warning('Probation review for %s not opened: %s', employee.employee_id, exc.message)
    logger.info('Probation rule: %s opened, %s skipped', len(opened), skipped)
    return {'opened': opened, 'skipped': skipped}




def _search(queryset, search: str):
    search = (search or '').strip()
    if not search:
        return queryset
    return queryset.filter(Q(full_name__icontains=search) | Q(employee_id__icontains=search))


def probation_pipeline(days_ahead: int = 90, search: str = '', user=None) -> list[dict]:
    """Everyone on probation whose probation ends within `days_ahead` days, or has already ended without a decision,
    optionally narrowed to names or employee IDs containing `search`, and to `user`'s data scope when given.
    A fixed number of queries whatever the headcount (the Leave Rules row, open reviews and extension counts read once)."""
    from django.db.models import Count
    from apps.hrms.services_leave_rules import rules
    today = timezone.localdate()
    settings_row = rules()
    open_cases = {case.employee_id: case for case in ReviewCase.objects.filter(case_type=CASE_PROBATION, status=CASE_OPEN)}
    extensions = dict(CaseDecision.objects.filter(case__case_type=CASE_PROBATION, outcome=OUTCOME_EXTEND)
                      .values_list('case__employee_id').annotate(total=Count('id')))
    rows = []
    people = _on_probation()
    if user is not None:
        from core.access import employees_in_scope
        people = people.filter(employees_in_scope(user)).distinct()
    for employee in _search(people, search).only('id', 'full_name', 'employee_id', 'designation', 'branch', 'date_of_joining',
                                         'probation_end_override', 'employment_status'):
        end = current_probation_end(employee, settings_row)
        if end is None or end > today + timedelta(days=days_ahead):
            continue
        case = open_cases.get(employee.pk)
        rows.append({
            'employee': {'id': str(employee.pk), 'name': employee.full_name, 'employee_id': employee.employee_id,
                         'designation': employee.designation or '', 'branch': employee.branch or ''},
            'probation_end': end.isoformat(), 'days_left': (end - today).days, 'extensions': extensions.get(employee.pk, 0),
            'case_id': str(case.pk) if case else None, 'case_number': case.number if case else None,
        })
    rows.sort(key=lambda row: row['days_left'])
    return rows

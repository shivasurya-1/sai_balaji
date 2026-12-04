"""
Company review cycles (Admin only): who is in a cycle (include / exclude rules plus eligibility), launch (one Review Case per
person), pause / resume, stop (open cases close; nothing is applied) and close (only when every case is decided or closed).
"""
from __future__ import annotations

import logging
from collections import Counter

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.performance.models_cases import CASE_CLOSED, CASE_CYCLE, CASE_OPEN, ReviewCase
from apps.performance.models_cycles import (
    CYCLE_CLOSED, CYCLE_DRAFT, CYCLE_LIVE, CYCLE_PAUSED, CYCLE_STOPPED, RULE_BRANCH, RULE_COMPANY, RULE_DEPARTMENT, RULE_PERSON,
    RULE_TEAM, CaseCycle, CycleScopeRule,
)
from apps.performance.services_cases import CaseError, close_case, open_case

logger = logging.getLogger(__name__)
MAX_TEAM_DEPTH = 12


def _unit_and_below(unit_id: str) -> set:
    from apps.accounts.models import OrgUnit
    found, frontier = {str(unit_id)}, {str(unit_id)}
    while frontier:
        frontier = {str(pk) for pk in OrgUnit.objects.filter(parent_id__in=frontier).values_list('id', flat=True)} - found
        found |= frontier
    return found


def _team_of(lead_id: str) -> set:
    """Everyone reporting to the lead, directly or at any level below."""
    from apps.accounts.models import User
    found, frontier = set(), {lead_id}
    for _level in range(MAX_TEAM_DEPTH):
        frontier = {str(pk) for pk in User.objects.filter(reporting_manager_id__in=frontier).values_list('id', flat=True)} - found
        if not frontier:
            break
        found |= frontier
    return found


def _rule_q(rule: CycleScopeRule) -> Q:
    today = timezone.localdate()
    if rule.kind == RULE_COMPANY:
        return Q(pk__isnull=False)
    if rule.kind == RULE_BRANCH:
        return Q(branch=rule.value)
    if rule.kind == RULE_DEPARTMENT:
        return Q(placements__position__org_unit_id__in=_unit_and_below(rule.value), placements__effective_from__lte=today) & (
            Q(placements__effective_to__isnull=True) | Q(placements__effective_to__gte=today))
    if rule.kind == RULE_TEAM:
        return Q(pk__in=_team_of(rule.value))
    if rule.kind == RULE_PERSON:
        return Q(pk=rule.value)
    return Q(pk__in=[])


def _eligible(cycle: CaseCycle):
    from apps.accounts.models import User
    from apps.hrms.models import SEP_CANCELLED, SEP_REJECTED
    people = User.objects.filter(is_active=True, is_superuser=False).exclude(employee_id='')
    if cycle.exclude_probation:
        people = people.exclude(employment_status=User.EMPLOYMENT_STATUS_PROBATION)
    if cycle.exclude_on_notice:
        # On notice: any separation request that was not rejected or cancelled (pending, stage 2 pending or approved).
        people = people.exclude(pk__in=User.objects.filter(separation_requests__isnull=False).exclude(
            separation_requests__status__in=[SEP_REJECTED, SEP_CANCELLED]).values('pk'))
    if cycle.joined_before:
        people = people.filter(date_of_joining__lt=cycle.joined_before)
    return people


def participants(cycle: CaseCycle):
    """Everyone the rules and eligibility settings put in the cycle (before launch) or its cases' people (after)."""
    from apps.accounts.models import User
    if cycle.status != CYCLE_DRAFT:
        return User.objects.filter(review_cases__cycle=cycle).distinct().order_by('full_name')
    rules = list(cycle.rules.all())
    included = [rule for rule in rules if not rule.is_exclude]
    if not included:
        return User.objects.none()
    include_q, exclude_q = Q(pk__in=[]), Q(pk__in=[])
    for rule in included:
        include_q |= _rule_q(rule)
    for rule in rules:
        if rule.is_exclude:
            exclude_q |= _rule_q(rule)
    chosen = User.objects.filter(include_q).exclude(pk__in=User.objects.filter(exclude_q).values('pk')).values('pk')
    return _eligible(cycle).filter(pk__in=chosen).distinct().order_by('full_name')


def preview(cycle: CaseCycle) -> dict:
    people = list(participants(cycle).only('id', 'full_name', 'employee_id', 'branch', 'designation'))
    return {
        'count': len(people),
        'by_branch': [{'branch': name or '—', 'count': count} for name, count in Counter(p.branch for p in people).most_common()],
        'people': [{'id': str(p.pk), 'name': p.full_name, 'employee_id': p.employee_id, 'branch': p.branch or '',
                    'designation': p.designation or ''} for p in people[:500]],
    }


def launch(cycle: CaseCycle, *, actor) -> dict:
    """Open one review per person (skipping anyone who already has an open cycle review, or is the Admin launching it)."""
    if cycle.status != CYCLE_DRAFT:
        raise CaseError('Only a draft cycle can be launched.')
    people = list(participants(cycle))
    if not people:
        raise CaseError('Nobody is in this cycle yet: add at least one rule that includes someone.')
    opened, skipped = 0, []
    for person in people:
        if person.pk == actor.pk or ReviewCase.objects.filter(employee=person, case_type=CASE_CYCLE, status=CASE_OPEN).exists():
            skipped.append(person.full_name)
            continue
        case = open_case(employee=person, actor=actor, case_type=CASE_CYCLE, title=f'{cycle.name} — {person.full_name}',
                         due_date=cycle.due_date, period_start=cycle.period_start, period_end=cycle.period_end,
                         reason=f'Cycle: {cycle.name}', allow_cycle=True)
        ReviewCase.objects.filter(pk=case.pk).update(cycle=cycle)
        opened += 1
    cycle.status, cycle.launched_at = CYCLE_LIVE, timezone.now()
    cycle.save(update_fields=['status', 'launched_at', 'updated_at'])
    logger.info('Cycle %s launched by %s: %s reviews', cycle.pk, actor.email, opened)
    return {'opened': opened, 'skipped': skipped}


def set_status(cycle: CaseCycle, *, actor, action: str, reason: str) -> CaseCycle:
    """pause / resume / stop / close, each with a reason (logged on the cycle)."""
    allowed = {'pause': ({CYCLE_LIVE}, CYCLE_PAUSED), 'resume': ({CYCLE_PAUSED}, CYCLE_LIVE),
               'stop': ({CYCLE_LIVE, CYCLE_PAUSED}, CYCLE_STOPPED), 'close': ({CYCLE_LIVE, CYCLE_PAUSED}, CYCLE_CLOSED)}
    if action not in allowed:
        raise CaseError('Unknown action.')
    if not reason.strip():
        raise CaseError('Say why.')
    from_states, to_state = allowed[action]
    if cycle.status not in from_states:
        raise CaseError(f'A {cycle.get_status_display().lower()} cycle cannot be {action}d.')
    open_cases = ReviewCase.objects.filter(cycle=cycle, status=CASE_OPEN)
    if action == 'close' and open_cases.exists():
        raise CaseError(f'{open_cases.count()} review(s) are still open: decide or close them first.')
    with transaction.atomic():
        if action == 'stop':
            for case in open_cases:
                close_case(case, actor=actor, reason=f'Cycle stopped: {reason.strip()}')
        cycle.status, cycle.status_reason = to_state, reason.strip()[:300]
        cycle.save(update_fields=['status', 'status_reason', 'updated_at'])
    return cycle


def progress(cycle: CaseCycle) -> dict:
    counts = Counter(ReviewCase.objects.filter(cycle=cycle).values_list('status', flat=True))
    return {'total': sum(counts.values()), 'open': counts.get(CASE_OPEN, 0), 'decided': counts.get('decided', 0),
            'closed': counts.get(CASE_CLOSED, 0)}

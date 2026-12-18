"""
Group-based approval routing (models_approval_groups.py).

    route_for(employee, workflow)  -> GroupRoute | None   the matching group's approvers, or None (old global rule applies)
    approver_pool_ids(user)        -> set of user ids     people who may act on a request designated to any of them

Rules, in order:
  * The first ACTIVE group (lowest priority number) that matches the employee and has at least one level for the workflow
    decides. Matching uses today's branch, seat, org unit and site, so a transfer changes the route from its effective date.
  * Each level resolves to a POOL of people (a role can have several holders; e.g. two Regional Admins - either may act).
    The first person in the pool is stamped on the request; approver_pool_ids lets the others act too.
  * The requester is never in their own pool. An empty pool falls back to the holders of the configured fallback role
    (Head Office HR), then to the company's approver fallback route, so a request never waits on nobody.
  * Inform-only levels never become approvers; their people are only notified.
  * At most two approving levels are stored on a request (L1 / L2); a later approving level is ignored and logged.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

from django.db.models import Q

from apps.accounts.models_approval_groups import ApprovalGroup, ApprovalGroupLevel, ApprovalRoutingSettings

logger = logging.getLogger(__name__)

POOL_KINDS = (ApprovalGroupLevel.KIND_ROLE_ANY, ApprovalGroupLevel.KIND_ROLE_BRANCH)


@dataclass
class GroupRoute:
    group: ApprovalGroup
    l1: object = None
    l2: object = None
    informed: list = field(default_factory=list)
    auto_approve: bool = False   # an approving level says "No approval": the request is approved on submission


# ── who the employee is ───────────────────────────────────────────────────────
def employee_branch(employee):
    """The employee's master branch today: a Branch transfer counts from its effective date (services_branch_transfer)."""
    from django.utils import timezone

    from apps.accounts.services_branch_transfer import branch_on
    return branch_on(employee, timezone.localdate())


class _Facts:
    """Lazily computed facts about one employee, shared by every group checked for them."""

    def __init__(self, employee):
        self.employee = employee
        self._cache: dict = {}

    def _get(self, key, compute):
        if key not in self._cache:
            self._cache[key] = compute()
        return self._cache[key]

    @property
    def branch(self):
        return self._get('branch', lambda: employee_branch(self.employee))

    @property
    def seat(self):
        from core.access import current_seat
        return self._get('seat', lambda: current_seat(self.employee))

    @property
    def unit_ids(self) -> set:
        from apps.accounts.services_approval import resolve_employee_org_unit_chain
        return self._get('units', lambda: set(resolve_employee_org_unit_chain(self.employee)))

    @property
    def site(self):
        from apps.hrms.services_project_sites import current_project
        return self._get('site', lambda: current_project(self.employee))


def _branch_matches(group: ApprovalGroup, facts: _Facts, branch_ids: set) -> bool:
    branch = facts.branch
    if group.branch_kind == ApprovalGroup.BRANCH_HEAD_OFFICE and not (branch and branch.is_headquarter):
        return False
    if group.branch_kind == ApprovalGroup.BRANCH_OTHER and (branch is None or branch.is_headquarter):
        return False
    return not branch_ids or (branch is not None and branch.pk in branch_ids)


def _site_matches(group: ApprovalGroup, facts: _Facts, site_ids: set) -> bool:
    if group.site_filter == ApprovalGroup.SITE_AT:
        return facts.site is not None
    if group.site_filter == ApprovalGroup.SITE_NOT:
        return facts.site is None
    if group.site_filter == ApprovalGroup.SITE_LISTED:
        return facts.site is not None and facts.site.pk in site_ids
    return True


def group_matches(group: ApprovalGroup, facts: _Facts) -> bool:
    """True when every criterion the group sets holds for the employee (an unset criterion matches everybody)."""
    if not _branch_matches(group, facts, {b.pk for b in group.branches.all()}):
        return False
    template_ids = {t.pk for t in group.role_templates.all()}
    if template_ids and not (facts.seat and facts.seat.permission_template_id in template_ids):
        return False
    unit_ids = {u.pk for u in group.org_units.all()}
    if unit_ids and not (unit_ids & facts.unit_ids):
        return False
    if group.chief_filter:
        is_chief = bool(facts.seat and facts.seat.is_chief)
        if is_chief != (group.chief_filter == ApprovalGroup.CHIEF_YES):
            return False
    return _site_matches(group, facts, {s.pk for s in group.sites.all()})


def matching_group(employee, workflow: str):
    """(group, its levels for `workflow`) for the first active matching group that has levels for it, else (None, [])."""
    facts = _Facts(employee)
    groups = ApprovalGroup.objects.filter(is_active=True, levels__workflow_type=workflow).distinct().prefetch_related(
        'branches', 'role_templates', 'org_units', 'sites',
    ).order_by('priority', 'name')
    for group in groups:
        if group_matches(group, facts):
            levels = list(group.levels.filter(workflow_type=workflow).select_related('approver_user').order_by('level'))
            return group, levels
    return None, []


# ── who a level means ─────────────────────────────────────────────────────────
def _usable(users, employee) -> list:
    seen, out = set(), []
    for user in users:
        if user is not None and user.is_active and user.pk != employee.pk and user.pk not in seen:
            seen.add(user.pk)
            out.append(user)
    return out


def _holders(seat_q: Q):
    """Active users holding, today, a seat matching `seat_q` (a Q over Position fields, prefixed 'placements__position__')."""
    from apps.accounts.models import User
    from core.access import _covers_today

    return User.objects.filter(_covers_today('placements__'), seat_q, is_active=True).distinct().order_by('full_name', 'email')


def role_holders(template_id, branch=None) -> list:
    """Holders of seats linked to role preset `template_id`; with `branch`, only seats in that branch (else, the region)."""
    if not template_id:
        return []
    base = Q(placements__position__permission_template_id=template_id)
    if branch is None:
        return list(_holders(base))
    in_branch = list(_holders(base & Q(placements__position__branch=branch)))
    if in_branch or not branch.region_id:
        return in_branch
    return list(_holders(base & Q(placements__position__branch__region_id=branch.region_id, placements__position__data_scope='region')))


def level_pool(level: ApprovalGroupLevel, employee) -> list:
    """Everyone the level names for this employee (never the employee themself), in a stable order."""
    from apps.accounts.services_approval import resolve_approver, resolve_employee_org_unit_chief
    from core.access import holders_of_position

    kind = level.approver_kind
    if kind in (ApprovalGroupLevel.KIND_REPORTING_MANAGER, ApprovalGroupLevel.KIND_HR, ApprovalGroupLevel.KIND_PROJECT_MANAGER):
        found = [resolve_approver(kind, employee)]
    elif kind == ApprovalGroupLevel.KIND_PERSON:
        found = [level.approver_user]
    elif kind == ApprovalGroupLevel.KIND_DEPARTMENT_HEAD:
        found = [resolve_employee_org_unit_chief(employee)]
    elif kind == ApprovalGroupLevel.KIND_SEAT:
        found = list(holders_of_position(level.approver_position_id).order_by('email')) if level.approver_position_id else []
    elif kind == ApprovalGroupLevel.KIND_ROLE_ANY:
        found = role_holders(level.approver_template_id)
    elif kind == ApprovalGroupLevel.KIND_ROLE_BRANCH:
        branch = employee_branch(employee)
        found = role_holders(level.approver_template_id, branch) if branch else []
    else:
        found = []
    return _usable(found, employee)


def fallback_pool(employee) -> list:
    """Who steps in for an empty level: the fallback role's holders, else the company approver fallback route."""
    settings_row = ApprovalRoutingSettings.objects.first()
    pool = _usable(role_holders(settings_row.fallback_template_id) if settings_row else [], employee)
    if pool:
        return pool
    from apps.accounts.services_reporting_line import resolve_approver_route
    return _usable([resolve_approver_route(employee).user], employee)


def route_for(employee, workflow: str) -> GroupRoute | None:
    """The approvers a group gives this employee for `workflow`, or None when no group covers them."""
    group, levels = matching_group(employee, workflow)
    if group is None:
        return None
    route, approvers = GroupRoute(group=group), []
    if any(level.approver_kind == ApprovalGroupLevel.KIND_AUTO_APPROVE and not level.is_inform_only for level in levels):
        route.auto_approve = True
        for level in levels:
            if level.is_inform_only:
                route.informed.extend(user for user in level_pool(level, employee) if user not in route.informed)
        return route
    for level in levels:
        pool = level_pool(level, employee) or fallback_pool(employee)
        if level.is_inform_only:
            route.informed.extend(user for user in pool if user not in route.informed)
        elif pool and pool[0] not in approvers:
            approvers.append(pool[0])
    if not approvers:
        # Only inform-only levels (the settings screen refuses this, but data can drift): never leave nobody to decide.
        approvers = fallback_pool(employee)[:1]
    if len(approvers) > 2:
        logger.warning('Approval group %s has more than two approving levels for %s; only the first two are used.', group.name, workflow)
    route.l1 = approvers[0] if approvers else None
    route.l2 = approvers[1] if len(approvers) > 1 else None
    route.informed = [user for user in route.informed if user not in approvers]
    return route


# ── who may act on a designated approver's behalf ─────────────────────────────
def approver_pool_ids(user) -> set:
    """`user` plus everyone who shares a role pool with them, so either of two Regional Admins (or any Head Office HR) can act
    on a request stamped with the other. Pools exist only for roles that an active group level or the fallback names."""
    from core.access import current_seat

    ids = {user.pk}
    seat = current_seat(user)
    if seat is None or not seat.permission_template_id:
        return ids
    template_id = seat.permission_template_id
    kinds = set(
        ApprovalGroupLevel.objects.filter(group__is_active=True, approver_template_id=template_id, approver_kind__in=POOL_KINDS)
        .values_list('approver_kind', flat=True)
    )
    if ApprovalRoutingSettings.objects.filter(fallback_template_id=template_id).exists():
        kinds.add(ApprovalGroupLevel.KIND_ROLE_ANY)
    if ApprovalGroupLevel.KIND_ROLE_ANY in kinds:
        ids.update(u.pk for u in role_holders(template_id))
    elif ApprovalGroupLevel.KIND_ROLE_BRANCH in kinds and seat.branch_id:
        ids.update(u.pk for u in role_holders(template_id, seat.branch))
    return ids


def is_pool_approver(user, designated_id) -> bool:
    """True when `user` is the designated approver or shares a role pool with them."""
    return bool(designated_id) and designated_id in approver_pool_ids(user)

"""
How a new leave / attendance-correction / work-from-home request starts: who is stamped as L1 and L2, whether it starts
at L2, the note shown when L1 is skipped, and who is only informed. One place, so the three request kinds never drift.

Without an approval group the old behaviour stays exactly as it was: a manager's own request (and one with no L1) goes
straight to L2. With a group the group's levels are followed as configured, managers included.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

SKIP_MANAGER_NOTE = "Manager stage skipped - managers' leave goes straight to HR."
SKIP_NO_L1_NOTE = 'Manager stage skipped - no manager assigned.'
AUTO_APPROVED_NOTE = 'Approved automatically - no approval is needed for this employee group.'


@dataclass
class RequestRoute:
    l1: object
    l2: object
    starts_at_l2: bool
    skipped_note: str = ''
    informed: list = field(default_factory=list)
    group_name: str = ''
    auto_approve: bool = False   # the employee's approval group says "No approval": approved the moment it is raised


def route_request(employee, workflow: str) -> RequestRoute:
    """The approvers and starting stage for a new request of `workflow` raised by `employee`."""
    from apps.accounts.services_approval import resolve_approval_route
    from core.access import can_manage_team

    l1, l2, group_route = resolve_approval_route(employee, workflow)
    if group_route is not None and group_route.auto_approve and l1 is None and l2 is None:   # a personal override still wins
        return RequestRoute(None, None, False, AUTO_APPROVED_NOTE, list(group_route.informed), group_route.group.name, True)
    if group_route is not None:
        informed = list(group_route.informed)
        if l1 is None:
            return RequestRoute(None, l2, True, SKIP_NO_L1_NOTE if l2 else '', informed, group_route.group.name)
        return RequestRoute(l1, l2, False, '', informed, group_route.group.name)
    if can_manage_team(employee):
        return RequestRoute(None, l2, True, SKIP_MANAGER_NOTE)
    if l1 is None:
        return RequestRoute(None, l2, True, SKIP_NO_L1_NOTE)
    return RequestRoute(l1, l2, False)


_NOTIFICATION_TYPES = {'leave': ('leave_applied', 'leave'), 'attendance_correction': ('regularization', 'regularization'),
                       'wfh': ('attendance', 'attendance')}


def notify_informed(route: RequestRoute, employee, workflow: str, reference_id: str, summary: str) -> int:
    """Tell each inform-only person about the request (an ordinary notice: nothing waits for them, no approve button).
    Returns how many were told. A notification failure never breaks the request (_notify swallows its own errors)."""
    if not route.informed:
        return 0
    from apps.notifications.signals import _notify

    notification_type, module = _NOTIFICATION_TYPES.get(workflow, ('attendance', 'attendance'))
    name = employee.full_name or employee.email
    for person in route.informed:
        _notify(person, 'For your information', f'{name}: {summary} (no action needed from you).',
                notification_type, module, reference_id, employee, for_approver=False)
    logger.info('Request %s (%s): %d inform-only notice(s) sent', reference_id, workflow, len(route.informed))
    return len(route.informed)

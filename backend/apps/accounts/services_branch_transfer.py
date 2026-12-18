"""
Branch transfer (Sai Balaji, 17 Dec 2026). Head Office HR moves a person to another master branch from an effective date,
optionally with a new seat and a new salary in the same step. Raised and applied at once by whoever holds
TRANSFER_PERMISSION (granted to the Head Office HR role only); no approval chain. Recorded as an EmploymentAction of type
BRANCH_TRANSFER, so it is audit-logged and reversible like every other action.

    branch_on(employee, day)          the employee's master branch on `day` (history first, else today's User.branch_fk)
    paid_by_branch_q(branch, day)     Q over User: whose master branch on `day` is `branch` - payroll's "the whole pay
                                      period is paid by the branch the person belongs to on its last day"
    transfer_branch(...)              raise + apply a transfer
    sync_due_master_branches(day)     copy a future-dated transfer onto User.branch / branch_fk once its day comes
"""
from __future__ import annotations

import datetime
import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import AuditLog, User
from apps.accounts.models_actions import ActionType, EmploymentAction
from apps.accounts.models_branch_history import EmployeeBranchHistory

logger = logging.getLogger(__name__)

TRANSFER_PERMISSION = 'employees.transfer_branch'
ACTION_CODE = 'BRANCH_TRANSFER'
SINCE_EVER = datetime.date(1900, 1, 1)


class BranchTransferError(Exception):
    """A transfer that cannot be made, with a message fit to show the user."""


def _covering(day) -> Q:
    return Q(effective_from__lte=day) & (Q(effective_to__isnull=True) | Q(effective_to__gte=day))


def branch_on(employee, day):
    """The Branch `employee` belonged to on `day`."""
    from apps.branch.models import Branch

    row = EmployeeBranchHistory.objects.filter(_covering(day), employee=employee).select_related('branch').first()
    if row is not None:
        return row.branch
    if EmployeeBranchHistory.objects.filter(employee=employee).exists():
        return None   # a day outside every recorded window (e.g. before the history starts)
    if employee.branch_fk_id:
        return Branch.objects.filter(pk=employee.branch_fk_id).first()
    name = (employee.branch or '').strip()
    return Branch.objects.filter(branch_name__iexact=name).first() if name else None


def paid_by_branch_q(branch, day) -> Q:
    """Users whose master branch on `day` is `branch`. For payroll: call with the pay period's LAST day."""
    covering = EmployeeBranchHistory.objects.filter(_covering(day), branch=branch).values('employee_id')
    transferred = EmployeeBranchHistory.objects.values('employee_id')
    untouched = ~Q(id__in=transferred) & (Q(branch_fk=branch) | Q(branch_fk__isnull=True, branch__iexact=branch.branch_name))
    return Q(id__in=covering) | untouched


def _action_type() -> ActionType:
    action_type, _ = ActionType.objects.get_or_create(code=ACTION_CODE, defaults={
        'name': 'Branch transfer', 'category': 'movement', 'effects': [{'handler': 'set_branch'}],
        'allow_backdating': True, 'max_backdate_days': 90, 'allow_future_dating': True, 'is_system': True,
    })
    return action_type


def _check(employee, branch, effective_date, actor) -> None:
    from core.permissions import has_perm

    if actor is None or not has_perm(actor, TRANSFER_PERMISSION):
        raise BranchTransferError('Only Head Office HR can transfer employees between branches.')
    if actor.pk == employee.pk:
        raise BranchTransferError('Nobody can transfer themselves.')
    if getattr(branch, 'status', 'active') != 'active':
        raise BranchTransferError(f'{branch.branch_name} is not active.')
    current = branch_on(employee, effective_date)
    if current is not None and current.pk == branch.pk:
        raise BranchTransferError(f'{employee.full_name} already belongs to {branch.branch_name} on that date.')
    latest = EmployeeBranchHistory.objects.filter(employee=employee).order_by('-effective_from').first()
    if latest is not None and effective_date <= latest.effective_from:
        raise BranchTransferError(f'The last transfer starts on {latest.effective_from:%d %b %Y}; a new one must start after it.')


def transfer_branch(employee, branch, effective_date, actor, *, position=None, annual_ctc=None, reason='', ip='') -> EmploymentAction:
    """Raise and apply a Branch transfer. `position` (a seat) and `annual_ctc` (a new salary from the same date) are optional."""
    from apps.accounts.services_actions import ActionConflictError, apply_employment_action

    _check(employee, branch, effective_date, actor)
    payload = {'branch_id': branch.pk, 'position_id': str(position.pk) if position else None,
               'annual_ctc': str(annual_ctc) if annual_ctc is not None else None}
    with transaction.atomic():
        action = EmploymentAction.objects.create(
            employee=employee, action_type=_action_type(), reason=reason[:100], effective_date=effective_date,
            payload=payload, created_by=actor, applied_by=actor, status=EmploymentAction.STATUS_APPROVED,
        )
        try:
            action = apply_employment_action(action)
        except ActionConflictError as exc:
            raise BranchTransferError(str(exc)) from exc
        AuditLog.objects.create(
            user=actor, action='branch_transfer', module='employees', object_id=str(employee.pk), branch=branch.branch_name,
            changes={'employee_id': employee.employee_id, 'from': action.previous_values.get('set_branch', {}).get('branch_name'),
                     'to': branch.branch_name, 'effective_date': effective_date.isoformat(), 'seat_changed': bool(position),
                     'salary_changed': annual_ctc is not None, 'action_id': str(action.pk)},
            ip_address=ip or None,
        )
    logger.info('Branch transfer %s: %s -> %s from %s by %s', action.pk, employee.pk, branch.pk, effective_date, actor.pk)
    return action


def _set_master(employee, branch) -> None:
    User.objects.filter(pk=employee.pk).update(branch_fk=branch, branch=branch.branch_name, updated_at=timezone.now())
    employee.branch_fk, employee.branch = branch, branch.branch_name
    # The master branch is always a punch location: drop it from the person's extra list so that list stays valid.
    from apps.hrms.models_punch_location import EmployeePunchLocation
    EmployeePunchLocation.objects.filter(employee=employee, branch=branch).delete()


def handle_set_branch(action: EmploymentAction, effect: dict) -> dict:
    """EFFECT_HANDLERS['set_branch']: close the old branch window, open the new one, move the seat and salary if asked."""
    from apps.branch.models import Branch

    employee, day = action.employee, action.effective_date
    branch = Branch.objects.get(pk=action.payload['branch_id'])
    old = branch_on(employee, day - datetime.timedelta(days=1)) or branch_on(employee, timezone.localdate())
    if not EmployeeBranchHistory.objects.filter(employee=employee).exists() and old is not None:
        EmployeeBranchHistory.objects.create(employee=employee, branch=old, effective_from=employee.date_of_joining or SINCE_EVER,
                                             effective_to=day - datetime.timedelta(days=1), created_by=action.applied_by)
    else:
        EmployeeBranchHistory.objects.filter(employee=employee, effective_to__isnull=True).update(effective_to=day - datetime.timedelta(days=1))
    EmployeeBranchHistory.objects.create(employee=employee, branch=branch, effective_from=day, employment_action=action,
                                         created_by=action.applied_by)
    if day <= timezone.localdate():
        _set_master(employee, branch)
    result = {'set_branch': {'branch_id': old.pk if old else None, 'branch_name': old.branch_name if old else ''}}
    if action.payload.get('position_id'):
        from apps.accounts.services_actions import _handle_set_placement
        result.update(_handle_set_placement(action, {'position_id': action.payload['position_id']}))
    if action.payload.get('annual_ctc'):
        from apps.accounts.services_branch_transfer_pay import record_transfer_salary
        result['set_salary'] = record_transfer_salary(action, branch)
    return result


def undo_set_branch(action: EmploymentAction) -> None:
    """Reverse a transfer: remove its window, reopen the one before it, and put the master branch back."""
    from apps.branch.models import Branch

    employee = action.employee
    EmployeeBranchHistory.objects.filter(employment_action=action).delete()
    previous = EmployeeBranchHistory.objects.filter(employee=employee).order_by('-effective_from').first()
    if previous is not None:
        previous.effective_to = None
        previous.save(update_fields=['effective_to', 'updated_at'])
    old_id = (action.previous_values.get('set_branch') or {}).get('branch_id')
    old = Branch.objects.filter(pk=old_id).first() if old_id else None
    if old is not None:
        _set_master(employee, old)
    if action.previous_values.get('set_salary'):
        from apps.accounts.services_branch_transfer_pay import undo_transfer_salary
        undo_transfer_salary(action.previous_values['set_salary'])


def sync_due_master_branches(day=None) -> int:
    """Put each future-dated transfer that has now started onto User.branch / branch_fk. Returns how many changed."""
    day = day or timezone.localdate()
    changed = 0
    for row in EmployeeBranchHistory.objects.filter(_covering(day), employment_action__isnull=False).select_related('employee', 'branch'):
        if row.employee.branch_fk_id != row.branch_id:
            _set_master(row.employee, row.branch)
            changed += 1
    return changed

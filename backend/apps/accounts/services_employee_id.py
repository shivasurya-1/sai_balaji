"""Issuing and checking employee IDs in the installation's format (EmployeeIdScheme).

- Employee / worker: letter + joining month + joining year + the next sequence number in that month for that letter
  (E1124002 = second employee who joined in November 2024). Employees and workers count separately.
- Temporary: prefix + a running number that never resets (E-001, E-002 ...).

The next number is one more than the highest already used, by an employee or by an unfinished hire draft, so IDs loaded
from the client's own records simply continue. Issuing locks the scheme row, so two hires at the same moment never get
the same number. A temporary worker who becomes an employee or worker gets a new ID from their original joining date."""
from __future__ import annotations

import logging
import re
from datetime import date

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import AuditLog, HireAction, User
from apps.accounts.models_employee_id import (
    CATEGORY_EMPLOYEE, CATEGORY_TEMPORARY, CATEGORY_WORKER, EmployeeIdCounter, EmployeeIdScheme,
)

logger = logging.getLogger(__name__)


def category_for(employment_type: str, scheme: EmployeeIdScheme | None = None) -> str:
    return (scheme or EmployeeIdScheme.current()).category_for(employment_type)


def is_temporary(user) -> bool:
    """True for a temporary worker: never has PF or ESI, and may or may not be paid through payroll."""
    return category_for(getattr(user, 'employee_type', '') or '') == CATEGORY_TEMPORARY


def _prefix(scheme: EmployeeIdScheme, category: str, joining_date: date | None) -> str:
    if category == CATEGORY_TEMPORARY:
        return scheme.temporary_prefix
    letter = scheme.worker_letter if category == CATEGORY_WORKER else scheme.employee_letter
    joined = joining_date or timezone.localdate()
    return f'{letter}{joined:%m%y}'


def _digits(scheme: EmployeeIdScheme, category: str) -> int:
    return scheme.temporary_digits if category == CATEGORY_TEMPORARY else scheme.sequence_digits


def _highest_number(prefix: str) -> int:
    """Highest sequence already used after `prefix`: by an employee (now, or before they were renumbered) or a hire draft."""
    used = list(User.objects.filter(employee_id__startswith=prefix).values_list('employee_id', flat=True))
    used += list(User.objects.filter(legacy_employee_code__startswith=prefix).values_list('legacy_employee_code', flat=True))
    used += list(HireAction.objects.filter(status=HireAction.STATUS_DRAFT, reserved_employee_id__startswith=prefix)
                 .values_list('reserved_employee_id', flat=True))
    numbers = [int(code[len(prefix):]) for code in used if code[len(prefix):].isdigit()]
    return max(numbers, default=0)


def ids_in_use(codes, exclude_user: User | None = None) -> set[str]:
    """Which of `codes` cannot be given to someone: held by an employee, the old ID of a renumbered one (links, search and
    device punches still find them by it), or reserved by an unfinished hire draft."""
    codes = {code for code in codes if code}
    if not codes:
        return set()
    people = User.objects.filter(Q(employee_id__in=codes) | Q(legacy_employee_code__in=codes))
    if exclude_user is not None:
        people = people.exclude(pk=exclude_user.pk)
    used = {code for pair in people.values_list('employee_id', 'legacy_employee_code') for code in pair}
    used |= set(HireAction.objects.filter(status=HireAction.STATUS_DRAFT, reserved_employee_id__in=codes)
                .values_list('reserved_employee_id', flat=True))
    return used & codes


def keep_clear_of(codes) -> None:
    """Move the counters past IDs that are given rather than issued (an import file), so a row without an ID never receives
    one that a later row brings with it. IDs in another format are ignored. Safe to repeat."""
    with transaction.atomic():
        scheme = EmployeeIdScheme.objects.select_for_update().get(pk=EmployeeIdScheme.current().pk)
        monthly = re.compile(rf'((?:{re.escape(scheme.employee_letter)}|{re.escape(scheme.worker_letter)})(?:0[1-9]|1[0-2])\d{{2}})(\d+)')
        temporary = re.compile(rf'({re.escape(scheme.temporary_prefix)})(\d+)')
        highest: dict[str, int] = {}
        for code in codes:
            found = temporary.fullmatch(code or '') or monthly.fullmatch(code or '')
            if found and len(found.group(2)) <= 9:
                highest[found.group(1)] = max(highest.get(found.group(1), 0), int(found.group(2)))
        for prefix, number in highest.items():
            counter, _ = EmployeeIdCounter.objects.select_for_update().get_or_create(prefix=prefix)
            if counter.last_number < number:
                counter.last_number = number
                counter.save(update_fields=['last_number', 'updated_at'])


def issue_employee_id(employment_type: str, joining_date: date | None = None) -> str:
    """The next free ID for someone of this employment type joining on `joining_date` (today when unknown)."""
    with transaction.atomic():
        scheme = EmployeeIdScheme.objects.select_for_update().get(pk=EmployeeIdScheme.current().pk)
        category = scheme.category_for(employment_type)
        prefix = _prefix(scheme, category, joining_date)
        counter, _ = EmployeeIdCounter.objects.select_for_update().get_or_create(prefix=prefix)
        number = max(counter.last_number, _highest_number(prefix)) + 1
        code = f'{prefix}{str(number).zfill(_digits(scheme, category))}'
        # An ID typed in by hand could hold the next number with different padding (E1124002 vs E11240002).
        while User.objects.filter(employee_id=code).exists():
            number += 1
            code = f'{prefix}{str(number).zfill(_digits(scheme, category))}'
        counter.last_number = number
        counter.save(update_fields=['last_number', 'updated_at'])
    return code


def release_employee_id(employee_id: str) -> bool:
    """Give back a number reserved by a discarded hire draft, only when it is still the newest number after its prefix and
    nobody holds it; otherwise it stays a gap rather than risk issuing it twice. True when it was given back."""
    with transaction.atomic():
        for counter in EmployeeIdCounter.objects.select_for_update().filter(prefix__in=[
            employee_id[:length] for length in range(1, len(employee_id))
        ]):
            suffix = employee_id[len(counter.prefix):]
            if not suffix.isdigit() or int(suffix) != counter.last_number:
                continue
            if User.objects.filter(employee_id=employee_id).exists():
                return False
            counter.last_number -= 1
            counter.save(update_fields=['last_number', 'updated_at'])
            return True
    return False


def preview_employee_id(employment_type: str, joining_date: date | None = None) -> str:
    """What issue_employee_id would hand out now, without reserving it (Settings preview)."""
    scheme = EmployeeIdScheme.current()
    category = scheme.category_for(employment_type)
    prefix = _prefix(scheme, category, joining_date)
    counter = EmployeeIdCounter.objects.filter(prefix=prefix).first()
    number = max(counter.last_number if counter else 0, _highest_number(prefix)) + 1
    return f'{prefix}{str(number).zfill(_digits(scheme, category))}'


def fits_joining_date(employee_id: str, employment_type: str, joining_date: date | None) -> bool:
    """True when the ID already has the right category and (for employees and workers) the right joining month."""
    scheme = EmployeeIdScheme.current()
    category = scheme.category_for(employment_type)
    prefix = _prefix(scheme, category, joining_date)
    return employee_id.startswith(prefix) and employee_id[len(prefix):].isdigit()


def format_error(employee_id: str, employment_type: str) -> str | None:
    """Why `employee_id` is not in the format for this employment type, or None when it is. Typed-in and imported IDs."""
    scheme = EmployeeIdScheme.current()
    category = scheme.category_for(employment_type)
    if category == CATEGORY_TEMPORARY:
        pattern = rf'{re.escape(scheme.temporary_prefix)}\d{{{scheme.temporary_digits},}}'
        example = f'{scheme.temporary_prefix}{"1".zfill(scheme.temporary_digits)}'
    else:
        letter = scheme.worker_letter if category == CATEGORY_WORKER else scheme.employee_letter
        pattern = rf'{re.escape(letter)}(0[1-9]|1[0-2])\d{{2}}\d{{{scheme.sequence_digits},}}'
        example = f'{letter}1124{"2".zfill(scheme.sequence_digits)}'
    if re.fullmatch(pattern, employee_id or ''):
        return None
    label = dict([(CATEGORY_EMPLOYEE, 'an employee'), (CATEGORY_WORKER, 'a worker'), (CATEGORY_TEMPORARY, 'a temporary worker')])[category]
    return f'{employee_id or "This ID"} is not in the format for {label} (for example {example}).'


def carry_records_to_new_id(user: User, old_id: str) -> None:
    """After an ID change: remember the old ID (links, search and device punches keep finding the person by it), never give
    it to anyone else, and move the records that store the ID as text."""
    from apps.hrms.models_project_assignment import ProjectAssignment

    if not old_id or old_id == user.employee_id:
        return
    User.objects.filter(pk=user.pk).update(legacy_employee_code=old_id)
    user.legacy_employee_code = old_id
    keep_clear_of([old_id])
    ProjectAssignment.objects.filter(employee_code=old_id).update(employee_code=user.employee_id)


@transaction.atomic
def renumber_after_type_change(user: User, old_type: str, changed_by=None, ip_address: str | None = None) -> str | None:
    """A temporary worker who becomes an employee or worker gets a new ID from their original joining date. Returns the
    new ID, or None when the change does not need one. The old ID is kept on the record and in the audit log."""
    scheme = EmployeeIdScheme.current()
    if scheme.category_for(old_type) != CATEGORY_TEMPORARY or scheme.category_for(user.employee_type) == CATEGORY_TEMPORARY:
        return None
    user.refresh_from_db(fields=['date_of_joining'])  # the edit form sets it as text
    old_id = user.employee_id
    new_id = issue_employee_id(user.employee_type, user.date_of_joining)
    user.employee_id = new_id
    user.save(update_fields=['employee_id', 'updated_at'])
    carry_records_to_new_id(user, old_id)
    AuditLog.objects.create(
        user=changed_by, action='employee_id_renumbered', module='accounts', object_id=str(user.pk),
        changes={'from': old_id, 'to': new_id, 'reason': f'{old_type} to {user.employee_type}'}, ip_address=ip_address,
    )
    logger.info('Employee %s renumbered %s -> %s after becoming %s', user.pk, old_id, new_id, user.employee_type)
    return new_id

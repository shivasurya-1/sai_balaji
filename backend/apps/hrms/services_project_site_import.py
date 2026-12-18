"""Assigning many workers to one project from an Excel sheet: build the sample, check a filled sheet, save it.

The check and the save share the same rules, and the same rules as assigning by hand (services_project_sites). A sheet is
saved completely or not at all, so a half-imported sheet never has to be sorted out by hand.
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from datetime import date, timedelta

from django.db import IntegrityError, transaction
from django.db.models.functions import Trim, Upper
from django.utils import timezone

from apps.accounts.models import AuditLog, User
from apps.accounts.services_employee_import_template import safe_cell
from apps.hrms.models_project import Project, ProjectSiteAssignment
from apps.hrms.serializers_project import MAX_WORKERS_PER_REQUEST
from apps.hrms.services_project_sites import (
    SiteAssignmentError,
    assignments_on,
    check_project_open,
    is_already_at,
    start_date_problem,
)
from apps.payroll.services_payroll_import_io import parse_date, read_tabular_rows, styled_workbook
from core.access import sees_all_branches

logger = logging.getLogger(__name__)

SHEET_NAME = 'Assign Workers'
WORKER_LIST_SHEET = 'Worker List'
HEADERS = ['Employee ID *', 'Employee Name', 'Starts On', 'Reason']
# Sample rows carry this in place of a real ID. They are skipped, so forgetting to delete them does no harm.
EXAMPLE_PREFIX = 'EXAMPLE'
MAX_REASON_LENGTH = 255

ACTION_NEW = 'new'
ACTION_MOVE = 'move'
ACTION_ALREADY_HERE = 'already_here'

_INSTRUCTIONS = [
    ('Employee ID *', 'Required. Copy it from the "Worker List" sheet, or pick it from the drop-down list. One row per person.'),
    ('Employee Name', 'Optional. When filled, it is checked against the Employee ID, so a mistyped ID is caught.'),
    ('Starts On', 'First day at this site, as DD-MM-YYYY. Leave it empty to start today.'),
    ('Reason', f'Optional, up to {MAX_REASON_LENGTH} characters.'),
    ('Rows starting EXAMPLE', 'These only show how to fill the sheet. They are skipped.'),
    ('Someone at another site', 'They are moved here. Their old site ends the day before they start, and the history is kept.'),
    ('Someone already here', 'Nothing changes for them.'),
    ('Limit', f'{MAX_WORKERS_PER_REQUEST} people in one sheet.'),
]


@dataclass
class ImportRow:
    """One good row: who moves, from when, and their latest assignment so far (None when they never had one)."""
    employee: User
    effective_from: date
    reason: str
    latest: ProjectSiteAssignment | None
    action: str


def assignable_workers(user, project: Project):
    """Active people `user` may put on this project: everyone for a company-wide seat, else the project's own branch."""
    people = User.objects.filter(is_active=True).exclude(employee_id='')
    if sees_all_branches(user):
        return people
    return people.annotate(branch_key=Upper(Trim('branch'))).filter(branch_key=project.branch.branch_name.strip().upper())


def build_worker_import_template(user, project: Project) -> bytes:
    """The sample workbook: the sheet to fill in, the list of people who can be assigned, and how to fill it."""
    import openpyxl
    from openpyxl.worksheet.datavalidation import DataValidation

    today = date.today()
    examples = [
        [f'{EXAMPLE_PREFIX}-1', 'Ravi Kumar', today, 'Site needs more masons'],
        [f'{EXAMPLE_PREFIX}-2', 'Lakshmi Devi', today, ''],
    ]
    workbook = openpyxl.load_workbook(io.BytesIO(styled_workbook(SHEET_NAME, HEADERS, examples, _INSTRUCTIONS)))
    sheet = workbook[SHEET_NAME]
    last_row = MAX_WORKERS_PER_REQUEST + len(examples) + 1
    for row in range(2, last_row + 1):
        sheet.cell(row=row, column=1).number_format = '@'   # text, so Excel never rewrites an ID as a number or date
        sheet.cell(row=row, column=3).number_format = 'DD-MM-YYYY'
    for letter, width in {'A': 18, 'B': 30, 'C': 16, 'D': 40}.items():
        sheet.column_dimensions[letter].width = width

    people_count = _add_worker_list(workbook, user, project, today)
    if people_count:
        picker = DataValidation(
            type='list', formula1=f"='{WORKER_LIST_SHEET}'!$A$2:$A${people_count + 1}", allow_blank=True, showErrorMessage=False,
        )
        sheet.add_data_validation(picker)
        picker.add(f'A2:A{last_row}')
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _add_worker_list(workbook, user, project: Project, today: date) -> int:
    """Adds the reference sheet of assignable people and where each works today. Returns how many are listed."""
    from openpyxl.styles import Font

    sheet = workbook.create_sheet(WORKER_LIST_SHEET, 1)
    sheet.append(['Employee ID', 'Employee Name', 'Type', 'Works At Today'])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    site_names = dict(
        ProjectSiteAssignment.objects.filter(assignments_on(today)).values_list('employee_id', 'project__name')
    )
    people = assignable_workers(user, project).order_by('full_name', 'employee_id')
    for pk, code, name, kind in people.values_list('pk', 'employee_id', 'full_name', 'employee_type'):
        sheet.append([safe_cell(code), safe_cell(name), safe_cell(kind), safe_cell(site_names.get(pk, ''))])
    for letter, width in {'A': 18, 'B': 32, 'C': 16, 'D': 34}.items():
        sheet.column_dimensions[letter].width = width
    sheet.freeze_panes = 'A2'
    sheet.auto_filter.ref = f'A1:D{sheet.max_row}'
    return sheet.max_row - 1


def check_worker_sheet(uploaded_file, user, project: Project) -> tuple[list[ImportRow], list[dict]]:
    """Read a filled sheet and check every row. Returns (good rows, errors). Saves nothing.
    Raises ValueError when the file itself cannot be used."""
    if project.status == Project.STATUS_COMPLETED:
        raise ValueError(f'{project.name} is completed; workers can no longer be assigned to it.')
    raw_rows = _filled_rows(uploaded_file)
    people = _people_by_code(user, project, {_code(row) for _number, row in raw_rows})
    latest = latest_assignments(person.pk for matches in people.values() for person in matches)

    good, errors, first_seen = [], [], {}
    for number, row in raw_rows:
        code = _code(row)
        try:
            if code and code in first_seen:
                raise ValueError(f'This person is already on row {first_seen[code]}.')
            first_seen.setdefault(code, number)
            good.append(_check_row(row, code, people.get(code, []), latest, project))
        except (ValueError, SiteAssignmentError) as exc:
            errors.append({'row': number, 'employee_code': code, 'error': str(exc)})
    return good, errors


def _filled_rows(uploaded_file) -> list[tuple[int, dict]]:
    rows = read_tabular_rows(uploaded_file, sheet_name=SHEET_NAME)
    # "Starts On" tells the sheet to fill in apart from the Worker List, which also has an Employee ID column: without this
    # check, uploading the Worker List by mistake would assign everybody.
    if rows and not {'employee id', 'starts on'} <= rows[0][1].keys():
        raise ValueError('The "Employee ID" and "Starts On" columns are missing. Download the sample and fill in its first sheet.')
    rows = [(number, row) for number, row in rows if not _code(row).startswith(EXAMPLE_PREFIX)]
    if not rows:
        raise ValueError('The sheet has no workers in it. Add one row for each worker, then upload it again.')
    if len(rows) > MAX_WORKERS_PER_REQUEST:
        raise ValueError(f'The sheet has {len(rows)} workers. Import at most {MAX_WORKERS_PER_REQUEST} at a time.')
    return rows


def _code(row: dict) -> str:
    raw = row.get('employee id')
    if isinstance(raw, float) and raw.is_integer():
        raw = int(raw)   # Excel can hand an all-digit ID over as 1001.0
    return str(raw if raw is not None else '').strip().upper()


def _people_by_code(user, project: Project, codes: set[str]) -> dict[str, list[User]]:
    people: dict[str, list[User]] = {}
    matches = assignable_workers(user, project).annotate(code_key=Upper(Trim('employee_id'))).filter(code_key__in=codes - {''})
    for person in matches:
        people.setdefault(person.code_key, []).append(person)
    return people


def latest_assignments(employee_ids, lock: bool = False) -> dict:
    """Each employee's most recent assignment, keyed by employee id."""
    rows = ProjectSiteAssignment.objects.filter(employee_id__in=list(employee_ids)).order_by('employee_id', 'effective_from')
    rows = rows.select_for_update() if lock else rows.select_related('project')
    return {row.employee_id: row for row in rows}   # oldest first, so the newest row is the one kept


def _check_row(row: dict, code: str, matches: list[User], latest: dict, project: Project) -> ImportRow:
    if not code:
        raise ValueError('Employee ID is missing.')
    if not matches:
        raise ValueError('No active employee with this ID that you can assign to this project.')
    if len(matches) > 1:
        raise ValueError('More than one employee has this ID. Assign them by name instead.')
    employee = matches[0]
    _check_name(str(row.get('employee name') or ''), employee)
    reason = str(row.get('reason') or '').strip()
    if len(reason) > MAX_REASON_LENGTH:
        raise ValueError(f'The reason is longer than {MAX_REASON_LENGTH} characters.')
    effective_from = _start_date(row.get('starts on'))
    current = latest.get(employee.pk)
    if is_already_at(current, project):
        return ImportRow(employee, current.effective_from, reason, current, ACTION_ALREADY_HERE)
    check_project_open(project, effective_from)
    if problem := start_date_problem(employee, current, effective_from):
        raise ValueError(problem)
    action = ACTION_MOVE if _must_close(current, effective_from) else ACTION_NEW
    return ImportRow(employee, effective_from, reason, current, action)


def _must_close(current: ProjectSiteAssignment | None, effective_from: date) -> bool:
    """True when the worker is still at their old site on the day they start here."""
    return current is not None and (current.effective_to is None or current.effective_to >= effective_from)


def _check_name(typed: str, employee: User) -> None:
    """A wrong ID would move the wrong person. Any shared word is enough, so short forms and word order do not matter."""
    words = set(typed.casefold().split())
    if words and not words & set(employee.full_name.casefold().split()):
        raise ValueError(f'This ID belongs to {employee.full_name}, but the sheet says {typed.strip()}. Check the ID.')


def _start_date(raw) -> date:
    if raw is None or str(raw).strip() == '':
        return date.today()
    try:
        return parse_date(raw, 'Starts On')
    except ValueError as exc:
        raise ValueError(f'"{raw}" is not a date. Write Starts On as DD-MM-YYYY, for example 17-12-2026.') from exc


def save_worker_rows(rows: list[ImportRow], project: Project, actor, file_name: str, ip_address: str | None) -> int:
    """Assign every checked row, all or nothing. Returns how many people were assigned (those already here are left alone)."""
    to_assign = [row for row in rows if row.action != ACTION_ALREADY_HERE]
    if not to_assign:
        return 0
    try:
        with transaction.atomic():
            _write(to_assign, project, actor)
            AuditLog.objects.create(
                user=actor, action='project_site_import', module='projects', object_id=str(project.id), ip_address=ip_address,
                changes={
                    'project': project.code, 'file': file_name,
                    'workers': [
                        {'employee': row.employee.employee_id, 'effective_from': str(row.effective_from), 'reason': row.reason}
                        for row in to_assign
                    ],
                },
            )
    except IntegrityError as exc:
        # Two people assigning the same worker at the same moment: the database allows one open site per worker.
        raise SiteAssignmentError('Someone else changed one of these workers just now. Nothing was saved; upload the sheet again.') from exc
    logger.info('%s worker(s) imported to project %s', len(to_assign), project.code)
    return len(to_assign)


def _write(rows: list[ImportRow], project: Project, actor) -> None:
    """Close the old sites and open the new ones in two statements, so 500 workers take about as long as a few. The latest
    assignments are read again under a lock, so a change made since the check is never overwritten."""
    latest = latest_assignments([row.employee.pk for row in rows], lock=True)
    closing, opening, now = [], [], timezone.now()
    for row in rows:
        current = latest.get(row.employee.pk)
        if is_already_at(current, project):
            raise SiteAssignmentError(f'{row.employee.full_name} was assigned here just now. Nothing was saved; upload the sheet again.')
        if problem := start_date_problem(row.employee, current, row.effective_from):
            raise SiteAssignmentError(problem)
        if _must_close(current, row.effective_from):
            current.effective_to = row.effective_from - timedelta(days=1)
            current.updated_at = now   # bulk_update does not set auto_now fields
            closing.append(current)
        opening.append(ProjectSiteAssignment(
            project=project, employee=row.employee, effective_from=row.effective_from, reason=row.reason, assigned_by=actor,
        ))
    ProjectSiteAssignment.objects.bulk_update(closing, ['effective_to', 'updated_at'])
    ProjectSiteAssignment.objects.bulk_create(opening)

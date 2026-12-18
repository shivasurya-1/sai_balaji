"""The salary statement workbook: the client's "Statement With Deductions" sheet layout, filled from a cycle's payslips.

Title rows 1-5 (company, state, SALARY STATEMENT, month, working days), two header rows 6-7 with the sheet's merges,
then one section per department (a title row, the employees, a TOTAL row) and a GRAND TOTAL. Values only, no formulas,
so the file reads the same in any spreadsheet program; the figures follow the sheet's formulas (see
services_salary_statement). Column AQ is extra: deductions the sheet has no column for, included in AG.
"""
from __future__ import annotations

import io
from decimal import Decimal

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import column_index_from_string, get_column_letter

from apps.accounts.models import Company
from apps.payroll.models import PayrollCycle
from apps.payroll.services_pay_periods import pay_month
from apps.payroll.services_salary_statement import StatementSection, ctc_years, statement_sections, working_days

SHEET_TITLE = 'Statement With Deductions'
LAST_COLUMN = 'AQ'
ACCOUNTING = '_(* #,##0_);_(* \\(#,##0\\);_(* "-"??_);_(@_)'
FONT_NAME = 'Times New Roman'
FIRST_DATA_ROW = 9
# Columns added up on the TOTAL rows (the sheet totals its money columns and the attendance).
TOTALLED = [get_column_letter(index) for index in range(column_index_from_string('O'), column_index_from_string('AQ') + 1)]

# Header text per column: (row 6, row 7). Widths are the sheet's.
GROUP_HEADERS = {
    'A': 'S.No', 'B': 'EMPLOYEE DETAILS', 'O': 'EPS WAGES', 'P': 'Employer Deductions', 'R': 'Gross Salary',
    'S': 'Fixed Salary Separations', 'W': 'Current Month CTC', 'AA': 'Earning Salary', 'AB': 'Employee Deductions',
    'AF': '10% HOLD FOR PERFORMANCE PAY', 'AG': 'Total Employee Deductions', 'AH': 'Employee Earnings',
    'AI': 'Earning Payable', 'AJ': 'Salary Advance Deductions', 'AM': 'Net Payable', 'AN': 'Current Month CTC',
    'AO': 'FIXED CTC', 'AP': 'Attendance', 'AQ': 'Other Deductions (LWF, adjustments, rounding)',
}
SUB_HEADERS = {
    'B': 'Employee Name', 'C': 'PF DEBIT MAXIMUM', 'D': 'PERFORMANCE', 'E': 'Employee Code', 'F': 'UAN NO',
    'G': 'ESIC NO', 'H': 'DATE OF JOINING', 'P': 'PF', 'Q': 'ESI', 'S': 'Basic +DA', 'T': 'HRA', 'U': 'Allowances',
    'V': 'Other Allowances', 'W': 'Basic +DA', 'X': 'HRA', 'Y': 'Allowances', 'Z': 'Other Allowances',
    'AB': 'Employee PF', 'AC': 'Employee ESI', 'AD': 'PT', 'AE': 'Income tax', 'AH': 'Arrears',
    'AJ': 'Salary Adv Paid', 'AK': 'Sal Adv Monthly instalment', 'AL': 'Outstanding Adv',
}
HEADER_MERGES = [
    'A6:A7', 'B6:H6', 'I6:I7', 'J6:J7', 'K6:K7', 'L6:L7', 'M6:M7', 'N6:N7', 'O6:O7', 'P6:Q6', 'R6:R7', 'S6:V6',
    'W6:Z6', 'AA6:AA7', 'AB6:AE6', 'AF6:AF7', 'AG6:AG7', 'AI6:AI7', 'AJ6:AL6', 'AM6:AM7', 'AN6:AN7', 'AO6:AO7',
    'AP6:AP7', 'AQ6:AQ7',
]
WIDTHS = {
    'A': 6.4, 'B': 40, 'C': 8.7, 'D': 12, 'E': 14, 'F': 16, 'G': 14, 'H': 13, 'I': 13, 'J': 13, 'K': 13, 'L': 13,
    'M': 13, 'N': 13, 'O': 12.7, 'P': 13, 'Q': 11.9, 'R': 15.3, 'S': 14, 'T': 12.1, 'U': 13.1, 'V': 13, 'W': 14,
    'X': 12.7, 'Y': 13.1, 'Z': 13, 'AA': 15, 'AB': 13, 'AC': 11.4, 'AD': 11.9, 'AE': 13, 'AF': 13.4, 'AG': 15.7,
    'AH': 12.3, 'AI': 15, 'AJ': 14, 'AK': 14, 'AL': 14, 'AM': 16, 'AN': 16, 'AO': 14, 'AP': 12, 'AQ': 18,
}
FILLS = {
    **{letter: 'FFB6D7A8' for letter in ('I', 'J', 'K', 'L', 'M', 'N', 'O', 'R', 'AM', 'AN', 'AO', 'AP')},
    **{letter: 'FFF9CB9C' for letter in ('P', 'AB', 'AG', 'AH', 'AJ', 'AQ')},
    'S': 'FFA2C4C9', 'W': 'FFE06666',
}
_THIN = Side(border_style='thin', color='FF000000')
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_CENTER = Alignment(horizontal='center', vertical='center', wrap_text=True)


def _cell(sheet, reference: str, value, *, bold=False, size=11, fill=None, number_format=None, align=None):
    cell = sheet[reference]
    cell.value = float(value) if isinstance(value, Decimal) else value
    cell.font = Font(name=FONT_NAME, bold=bold, size=size)
    cell.border = _BORDER
    cell.alignment = align or _CENTER
    if fill:
        cell.fill = PatternFill('solid', fgColor=fill)
    if number_format:
        cell.number_format = number_format
    return cell


def _write_title(sheet, cycle: PayrollCycle, days: int) -> None:
    company = Company.objects.first()
    branch = cycle.branch if cycle.branch_id else None
    month = pay_month(cycle)
    sheet.merge_cells(f'A1:{LAST_COLUMN}1')
    _cell(sheet, 'A1', company.company_name if company else '', bold=True, size=24)
    _cell(sheet, 'A2', (branch.state.name.upper() if branch and branch.state_id else ''), bold=True, size=12)
    _cell(sheet, 'B2', branch.branch_name if branch else '', bold=True, size=12)
    _cell(sheet, 'A3', 'SALARY STATEMENT', bold=True, size=24)
    _cell(sheet, 'B3', f"Pay period {cycle.cycle_start:%d %b %Y} to {cycle.cycle_end:%d %b %Y}", bold=True, size=12)
    for row, label, value in ((4, 'MONTH', month.strftime('%b %Y').upper()),
                              (5, 'TOTAL WORKING DAYS IN THIS MONTH', days)):
        sheet.merge_cells(f'W{row}:Z{row}')
        _cell(sheet, f'W{row}', label, bold=True, fill='FFFFFFFF')
        _cell(sheet, f'AA{row}', value, bold=True)
    sheet.row_dimensions[1].height = 31


def _write_headers(sheet, cycle: PayrollCycle) -> None:
    years = ctc_years(cycle)
    groups = {**GROUP_HEADERS, **{letter: f'CTC {year}' for letter, year in zip('IJKLMN', years)}}
    for index in range(1, column_index_from_string(LAST_COLUMN) + 1):
        letter = get_column_letter(index)
        _cell(sheet, f'{letter}6', groups.get(letter), bold=True, size=10, fill=FILLS.get(letter))
        _cell(sheet, f'{letter}7', SUB_HEADERS.get(letter), bold=True, size=10)
        sheet.column_dimensions[letter].width = WIDTHS.get(letter, 13)
    for merge in HEADER_MERGES:
        sheet.merge_cells(merge)
    # The sheet keeps the older CTC years folded away; they stay in the file, hidden.
    for letter in ('K', 'L', 'M'):
        sheet.column_dimensions[letter].hidden = True
    sheet.row_dimensions[6].height = 26
    sheet.row_dimensions[7].height = 52


def _write_employee(sheet, row_number: int, serial: int, row: dict) -> None:
    _cell(sheet, f'A{row_number}', serial)
    left = Alignment(horizontal='left', vertical='center')
    for letter in ('B', 'E', 'F', 'G'):
        _cell(sheet, f'{letter}{row_number}', row.get(letter), align=left)
    for letter in ('C', 'D'):
        _cell(sheet, f'{letter}{row_number}', row.get(letter))
    _cell(sheet, f'H{row_number}', row.get('H'), number_format='DD-MM-YYYY')
    for index in range(column_index_from_string('I'), column_index_from_string(LAST_COLUMN) + 1):
        letter = get_column_letter(index)
        _cell(sheet, f'{letter}{row_number}', row.get(letter), number_format='General' if letter == 'AP' else ACCOUNTING,
              align=Alignment(horizontal='right', vertical='center'))


def _write_total(sheet, row_number: int, label: str, rows: list[dict]) -> None:
    _cell(sheet, f'B{row_number}', label, bold=True, size=12)
    for letter in TOTALLED:
        amounts = [row[letter] for row in rows if row.get(letter) is not None]
        total = sum(amounts, Decimal('0')) if amounts else None
        _cell(sheet, f'{letter}{row_number}', total, bold=True, size=12,
              number_format='General' if letter == 'AP' else ACCOUNTING, align=Alignment(horizontal='right'))


def _write_sections(sheet, sections: list[StatementSection]) -> int:
    row_number = FIRST_DATA_ROW - 1
    serial = 0
    for section in sections:
        sheet.merge_cells(f'A{row_number}:{LAST_COLUMN}{row_number}')
        _cell(sheet, f'A{row_number}', section.title, bold=True, size=14)
        row_number += 1
        for row in section.rows:
            serial += 1
            _write_employee(sheet, row_number, serial, row)
            row_number += 1
        _write_total(sheet, row_number, 'TOTAL', section.rows)
        row_number += 2      # a blank line before the next section's title
    if len(sections) > 1:
        _write_total(sheet, row_number, 'GRAND TOTAL', [row for section in sections for row in section.rows])
    return serial


def build_salary_statement(cycle: PayrollCycle) -> tuple[bytes, int]:
    """(xlsx bytes, number of employees) for the cycle's payslips."""
    sections = statement_sections(cycle)
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = SHEET_TITLE
    _write_title(sheet, cycle, working_days(sections))
    _write_headers(sheet, cycle)
    count = _write_sections(sheet, sections)
    sheet.freeze_panes = f'C{FIRST_DATA_ROW}'
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue(), count


def salary_statement_filename(cycle: PayrollCycle) -> str:
    branch = cycle.branch.branch_name if cycle.branch_id else 'All'
    return f"Salary_Statement_{pay_month(cycle):%m-%Y}_{branch.replace(' ', '_')}.xlsx"

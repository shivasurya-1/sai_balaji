"""Loan papers: the agreement signed when a loan is given, the closure certificate signed when it is settled, the statement, and
the Excel exports. Company name and logo come from Settings > Company Info; every figure comes from the loan itself."""
import io
import textwrap
from decimal import Decimal
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.accounts.models import Company
from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanType
from apps.payroll.services_loan_statement import loan_totals, loan_transactions
from apps.payroll.services_payslip_pdf import GREY, INK, LAVENDER, LINE, NAVY_DARK, amount_in_words
from apps.payroll.services_pdf_branding import draw_company_logo, draw_company_title

MARGIN = 18 * mm
HALF = 87 * mm
HEADER_HEIGHT = 34 * mm
INTEREST_NAMES = {LoanType.INTEREST_NONE: 'No interest', LoanType.INTEREST_SIMPLE: 'flat', LoanType.INTEREST_REDUCING: 'on the reducing balance'}
BODY = ParagraphStyle('body', fontName='Helvetica', fontSize=9.5, leading=14, textColor=INK)
SMALL = ParagraphStyle('small', parent=BODY, fontSize=8, leading=11)
RIGHT = ParagraphStyle('right', parent=SMALL, alignment=2)
HEAD = ParagraphStyle('head', parent=BODY, fontName='Helvetica-Bold', fontSize=10.5, leading=15, spaceBefore=8, spaceAfter=3)


def rupees(amount) -> str:
    """Rs. 1,25,000.00 (the PDF fonts have no rupee sign)."""
    amount = Decimal(amount)
    whole, _, paise = f'{abs(amount):.2f}'.partition('.')
    head, groups = whole[:-3], [whole[-3:]]
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f'{"-" if amount < 0 else ""}Rs. {",".join(groups)}.{paise}'


def _day(value) -> str:
    return value.strftime('%d %b %Y') if value else '-'


def loan_reference(loan: EmployeeLoan) -> str:
    return f'LN-{loan.disbursement_date:%Y%m}-{str(loan.id)[:6].upper()}'


def interest_text(loan: EmployeeLoan) -> str:
    kind, rate = loan.interest
    return INTEREST_NAMES[kind] if kind == LoanType.INTEREST_NONE else f'{Decimal(rate):.2f}% a year, {INTEREST_NAMES[kind]}'


def _company_name() -> str:
    company = Company.objects.first()
    return company.company_name if company else 'The company'


def _document(title: str, reference: str, story: list) -> bytes:
    company = Company.objects.first()
    place = ', '.join(filter(None, [company.address, company.city, company.state])) if company else ''

    def header(canvas, doc):
        width, height = A4
        canvas.saveState()
        canvas.setFillColor(NAVY_DARK)
        canvas.rect(0, height - HEADER_HEIGHT, width, HEADER_HEIGHT, fill=1, stroke=0)
        left = MARGIN + draw_company_logo(canvas, company, MARGIN, height - 7 * mm)
        canvas.setFillColor(colors.white)
        right = width - MARGIN - canvas.stringWidth(title.upper(), 'Helvetica-Bold', 11) - 6 * mm
        draw_company_title(canvas, _company_name(), left, height - 15 * mm, right)
        canvas.setFont('Helvetica-Bold', 11)
        canvas.drawRightString(width - MARGIN, height - 15 * mm, title.upper())
        canvas.setFont('Helvetica', 8)
        for offset, line in enumerate(textwrap.wrap(place, 62)[:2]):
            canvas.drawString(left, height - (21 + 4 * offset) * mm, line)
        canvas.drawRightString(width - MARGIN, height - 21 * mm, f'Ref. {reference}')
        canvas.setFillColor(GREY)
        canvas.drawString(MARGIN, 10 * mm, f'{reference} | {title}')
        canvas.drawRightString(width - MARGIN, 10 * mm, f'Page {doc.page}')
        canvas.restoreState()

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=HEADER_HEIGHT + 7 * mm,
                      bottomMargin=18 * mm, title=f'{title} {reference}').build(story, onFirstPage=header, onLaterPages=header)
    return buffer.getvalue()


def _facts(pairs: list[tuple[str, str]]) -> Table:
    """Two label/value pairs on a line."""
    cells = [Paragraph(f'<font size="7.5" color="{GREY.hexval()}">{escape(label)}</font><br/><b>{escape(str(value))}</b>', BODY) for label, value in pairs]
    if len(cells) % 2:
        cells.append('')
    table = Table([cells[i:i + 2] for i in range(0, len(cells), 2)], colWidths=[HALF, HALF])
    table.setStyle(TableStyle([('LINEBELOW', (0, 0), (-1, -1), 0.4, LINE), ('LEFTPADDING', (0, 0), (-1, -1), 0), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    return table


def _grid(headers: list[str], rows: list[list], widths: list, money_from: int) -> Table:
    body = [[Paragraph(f'<b>{escape(header)}</b>', SMALL) for header in headers]]
    body += [[Paragraph(escape(str(value)), RIGHT if index >= money_from else SMALL) for index, value in enumerate(row)] for row in rows]
    table = Table(body, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), 0.3, LINE), ('BACKGROUND', (0, 0), (-1, 0), LAVENDER), ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    return table


def _signatures() -> KeepTogether:
    def block(role):
        return Paragraph(f'<br/><br/><br/>______________________________<br/><b>{role}</b><br/>Name:<br/>Date:<br/>Place:', BODY)
    table = Table([[block('For the company (giver)'), block('Employee (receiver)')]], colWidths=[HALF, HALF])
    table.setStyle(TableStyle([('LEFTPADDING', (0, 0), (-1, -1), 0)]))
    return KeepTogether([Spacer(1, 6 * mm), table])


def _parties(loan: EmployeeLoan) -> list[tuple[str, str]]:
    employee = loan.employee
    return [('Employee', employee.full_name), ('Employee ID', employee.employee_id or '-'),
            ('Designation', employee.designation or '-'), ('Branch', employee.branch or '-')]


def _terms(loan: EmployeeLoan, first_due) -> list[str]:
    return [
        f'{escape(_company_name())} has given {escape(loan.employee.full_name)} {rupees(loan.principal_amount)} '
        f'(Rupees {escape(amount_in_words(loan.principal_amount).capitalize())}) on {_day(loan.disbursement_date)} as a {escape(loan.loan_type.name.lower())}.',
        'The amount carries no interest.' if loan.interest[0] == LoanType.INTEREST_NONE else f'Interest is charged at {escape(interest_text(loan))}.',
        f'It is repaid through a monthly deduction from salary as shown in the schedule below, starting {_day(first_due)}.',
        'The monthly deduction may be changed for a month, or from then on, when both sides agree. An amount not deducted in a month stays due and is recovered later.',
        'The employee may repay part or all of the balance at any time in cash, by bank transfer, UPI or cheque. Every such payment is recorded with its proof.',
        'If the employee leaves the company, the balance still due becomes payable in the final settlement.',
    ]


def agreement_pdf(loan: EmployeeLoan) -> bytes:
    """The opening paper, for the company and the employee to sign. Shows the terms agreed and the schedule as it stands."""
    missed = (LoanEmiSchedule.STATUS_DEFERRED, LoanEmiSchedule.STATUS_SKIPPED)
    rows, totals = [row for row in loan.emi_schedule.all() if row.status not in missed], loan_totals(loan)
    facts = [*_parties(loan), ('Type', loan.loan_type.name), ('Date given', _day(loan.disbursement_date)),
             ('Amount', rupees(loan.principal_amount)), ('Interest', interest_text(loan)),
             ('Instalments', str(len(rows))), ('Total to repay', rupees(totals['payable']))]
    if totals['paid_outside']:
        facts.append(('Already repaid directly', rupees(totals['paid_outside'])))
    schedule = [[row.installment_number, _day(row.due_date), rupees(row.principal_component), rupees(row.interest_component), rupees(row.emi_amount)]
                for row in rows]
    story = [_facts(facts), Paragraph('Terms', HEAD)]
    terms = _terms(loan, min((row.due_date for row in rows), default=None))
    story += [Paragraph(f'{index}. {term}', BODY) for index, term in enumerate(terms, start=1)]
    if loan.notes:
        story.append(Paragraph(f'Note: {escape(loan.notes)}', BODY))
    story += [Paragraph('Repayment schedule', HEAD),
              _grid(['No.', 'Due date', 'Principal', 'Interest', 'Deduction'], schedule, [16 * mm, 38 * mm, 40 * mm, 40 * mm, 40 * mm], 2),
              _signatures()]
    return _document('Loan agreement', loan_reference(loan), story)


def closure_pdf(loan: EmployeeLoan) -> bytes:
    """The closing paper: nothing more is owed on this loan. Only for a closed loan."""
    totals = loan_totals(loan)
    facts = [*_parties(loan), ('Amount given', rupees(loan.principal_amount)), ('Date given', _day(loan.disbursement_date)),
             ('Recovered through payroll', rupees(totals['paid_through_payroll'])), ('Paid directly', rupees(totals['paid_outside'])),
             ('Total received', rupees(totals['paid'])), ('Closed on', _day(loan.closed_on))]
    if totals['interest_waived']:
        facts.append(('Interest waived', rupees(totals['interest_waived'])))
    certificate = (
        f'{escape(_company_name())} confirms that the {escape(loan.loan_type.name.lower())} of {rupees(loan.principal_amount)} given to '
        f'{escape(loan.employee.full_name)} ({escape(loan.employee.employee_id or "-")}) on {_day(loan.disbursement_date)} is settled and closed. '
        'No amount is due from the employee on this loan, and no further deduction will be made for it.'
    )
    story = [_facts(facts), Paragraph('Certificate', HEAD), Paragraph(certificate, BODY)]
    if loan.status == EmployeeLoan.STATUS_FORECLOSED:
        story.append(Paragraph('The remaining balance was settled outside payroll.', BODY))
    story += [Paragraph('Transactions', HEAD), _transactions_grid(loan), _signatures()]
    return _document('Loan closure', loan_reference(loan), story)


def _transactions_grid(loan: EmployeeLoan) -> Table:
    rows = [[_day(entry['date']), entry['title'] + (f' ({entry["detail"]})' if entry['detail'] else ''),
             rupees(entry['given']) if entry['given'] else '', rupees(entry['paid']) if entry['paid'] else '', rupees(entry['balance'])]
            for entry in loan_transactions(loan)]
    return _grid(['Date', 'Transaction', 'Given', 'Paid', 'Principal left'], rows, [24 * mm, 66 * mm, 28 * mm, 28 * mm, 28 * mm], 2)


def statement_pdf(loan: EmployeeLoan) -> bytes:
    totals = loan_totals(loan)
    facts = [*_parties(loan), ('Type', loan.loan_type.name), ('Interest', interest_text(loan)),
             ('Total to repay', rupees(totals['payable'])), ('Paid till date', rupees(totals['paid'])),
             ('Balance', rupees(totals['left'])), ('Status', loan.get_status_display()),
             ('Instalments paid / left', f'{totals["instalments_paid"]} / {totals["instalments_left"]}'),
             ('Months not paid', str(totals['months_missed']))]
    return _document('Loan statement', loan_reference(loan), [_facts(facts), Paragraph('Transactions', HEAD), _transactions_grid(loan)])


# ── Excel ────────────────────────────────────────────────────────────────────
LOAN_HEADERS = ['Reference', 'Employee ID', 'Employee', 'Branch', 'Type', 'Date given', 'Amount given', 'Interest', 'Total to repay', 'Paid till date',
                'Balance', 'Instalments paid', 'Instalments left', 'Months not paid', 'Next deduction', 'Status', 'Closed on']
TRANSACTION_HEADERS = ['Reference', 'Employee ID', 'Employee', 'Date', 'Transaction', 'Details', 'Given', 'Paid', 'Principal', 'Interest', 'Principal left']


def _workbook(sheets: list[tuple[str, list[str], list[list]]]) -> bytes:
    from apps.dashboard.services_report_formats import _xlsx_value   # writes formula-looking text as plain text

    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, headers, rows in sheets:
        sheet = workbook.create_sheet(title)
        sheet.append(headers)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for row in rows:
            sheet.append([_xlsx_value(value) for value in row])
        sheet.freeze_panes = 'A2'
        for index, header in enumerate(headers, start=1):
            width = max([len(header)] + [len(str(row[index - 1] or '')) for row in rows[:200]])
            sheet.column_dimensions[get_column_letter(index)].width = min(width + 2, 45)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def loans_xlsx(loans) -> bytes:
    """Every loan on one sheet with its totals, and every transaction on another."""
    register, transactions = [], []
    for loan in loans:
        totals, who = loan_totals(loan), [loan_reference(loan), loan.employee.employee_id, loan.employee.full_name]
        register.append([*who, loan.employee.branch, loan.loan_type.name, _day(loan.disbursement_date), loan.principal_amount, interest_text(loan),
                         totals['payable'], totals['paid'], totals['left'], totals['instalments_paid'], totals['instalments_left'],
                         totals['months_missed'], totals['next_due_date'] or '', loan.get_status_display(), _day(loan.closed_on)])
        transactions += [[*who, _day(entry['date']), entry['title'], entry['detail'], entry['given'], entry['paid'], entry['principal'],
                          entry['interest'], entry['balance']] for entry in loan_transactions(loan)]
    return _workbook([('Loans', LOAN_HEADERS, register), ('Transactions', TRANSACTION_HEADERS, transactions)])

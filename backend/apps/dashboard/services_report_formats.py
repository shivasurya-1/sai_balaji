"""Excel and PDF versions of a report (CSV stays in services_report_delivery).

Both are built from the same ReportData the CSV uses, so the formats always agree. Text cells that look like a formula
are written as plain text in Excel (no formula injection). A 'Total' row, when a report has one, is shown in bold."""
from __future__ import annotations

import datetime
import io
from decimal import Decimal

from apps.dashboard.services_reports import ReportData

FORMATS = {
    'csv': ('text/csv; charset=utf-8', 'csv'),
    'xlsx': ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'xlsx'),
    'pdf': ('application/pdf', 'pdf'),
}
# A PDF is for reading or printing; past this many rows, Excel is the right format.
PDF_MAX_ROWS = 3000


def _company_name() -> str:
    from apps.accounts.models import Company
    company = Company.objects.first()
    return company.name if company else ''


def _is_total(row: list) -> bool:
    return bool(row) and row[0] == 'Total'


def render_xlsx(data: ReportData, title: str) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = title[:31]
    sheet.append(list(data.headers))
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in data.rows:
        sheet.append([_xlsx_value(value) for value in row])
        if _is_total(row):
            for cell in sheet[sheet.max_row]:
                cell.font = Font(bold=True)
    sheet.freeze_panes = 'A2'
    for index, header in enumerate(data.headers, start=1):
        width = max([len(str(header))] + [len(str(row[index - 1])) for row in data.rows[:200] if index - 1 < len(row)])
        sheet.column_dimensions[get_column_letter(index)].width = min(max(width + 2, 8), 40)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _xlsx_value(value):
    if isinstance(value, (int, float, Decimal)):
        return value
    text = '' if value is None else str(value)
    return "'" + text if text[:1] in ('=', '+', '-', '@') else text


def _pdf_text(value) -> str:
    if isinstance(value, Decimal):
        return f'{value:,}'   # Indian-style grouping is not needed in a print-out; commas keep large amounts readable
    return '' if value is None else str(value)


def render_pdf(data: ReportData, title: str, filters_text: str = '') -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

    buffer = io.BytesIO()
    page = landscape(A4)
    doc = SimpleDocTemplate(buffer, pagesize=page, leftMargin=10 * mm, rightMargin=10 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title=title)
    styles = getSampleStyleSheet()
    cell_style = styles['BodyText'].clone('cell', fontSize=6.5, leading=8)
    head_style = cell_style.clone('head', fontName='Helvetica-Bold')
    story = [Paragraph(f'{_company_name()} — {title}', styles['Title']),
             Paragraph(f'Generated {datetime.datetime.now():%d %b %Y %H:%M}' + (f' · {filters_text}' if filters_text else ''),
                       styles['Normal']),
             Spacer(1, 4 * mm)]
    rows = data.rows[:PDF_MAX_ROWS]
    if not rows:
        story.append(Paragraph('No rows for these filters.', styles['Normal']))
    else:
        table_rows = [[Paragraph(str(header), head_style) for header in data.headers]]
        table_rows += [[Paragraph(_pdf_text(value), cell_style) for value in row] for row in rows]
        width = (page[0] - 20 * mm) / max(len(data.headers), 1)
        table = LongTable(table_rows, colWidths=[width] * len(data.headers), repeatRows=1)
        style = [('GRID', (0, 0), (-1, -1), 0.25, colors.grey), ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e8eaf0')),
                 ('VALIGN', (0, 0), (-1, -1), 'TOP')]
        if _is_total(rows[-1]):
            style.append(('BACKGROUND', (0, len(table_rows) - 1), (-1, len(table_rows) - 1), colors.HexColor('#f3f4f6')))
        table.setStyle(TableStyle(style))
        story.append(table)
        if len(data.rows) > PDF_MAX_ROWS:
            story.append(Paragraph(f'Showing the first {PDF_MAX_ROWS} of {len(data.rows)} rows. Download Excel for all of them.',
                                   styles['Normal']))
    doc.build(story)
    return buffer.getvalue()

"""Low-level Excel (.xlsx) / CSV parsing and styled template builder for Payroll Import Hub."""
import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

_ZERO = Decimal('0')
_TWO_DP = Decimal('0.01')


def norm_header(raw) -> str:
    text = str(raw or '').strip().lower()
    text = re.sub(r'\(.*?\)', '', text)
    text = text.replace('*', '').replace('_', ' ').replace('-', ' ')
    return re.sub(r'\s+', ' ', text).strip()


def parse_decimal(raw, label: str, *, required: bool = False, allow_zero: bool = True) -> Decimal:
    if raw is None or str(raw).strip() == '':
        if required:
            raise ValueError(f'{label} is required.')
        return _ZERO
    cleaned = str(raw).strip().replace(',', '').replace('₹', '')
    try:
        val = Decimal(cleaned)
    except (InvalidOperation, ValueError):
        raise ValueError(f'{label} must be a valid number (got "{raw}").')
    if val < 0 or (not allow_zero and val <= 0):
        raise ValueError(f'{label} must be {"non-negative" if allow_zero else "greater than 0"}.')
    return val.quantize(_TWO_DP, rounding=ROUND_HALF_UP)


def parse_date(raw, label: str) -> date:
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    text = str(raw or '').strip()
    if not text:
        raise ValueError(f'{label} is required (YYYY-MM-DD).')
    for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%Y/%m/%d'):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f'{label} must be a valid date like YYYY-MM-DD (got "{text}").')


MAX_IMPORT_BYTES = 5 * 1024 * 1024   # the project's upload limit
MAX_IMPORT_ROWS = 5000               # well above Sai Balaji's headcount; stops a runaway sheet


def read_tabular_rows(uploaded_file, sheet_name: str | None = None) -> list[tuple[int, dict[str, object]]]:
    """Read an uploaded .xlsx or .csv file into [(excel_row_num, {normalized_header: value}), ...]. Only .xlsx and .csv,
    at most 5 MB and 5,000 rows; a file that cannot be read is a ValueError (shown to the user), never a server error.
    An .xlsx is read from the sheet called `sheet_name` when there is one, otherwise from the sheet that was open when saved."""
    name = (getattr(uploaded_file, 'name', '') or '').lower()
    if not (name.endswith('.xlsx') or name.endswith('.csv')):
        raise ValueError('Upload the template as .xlsx or .csv.')
    if (getattr(uploaded_file, 'size', 0) or 0) > MAX_IMPORT_BYTES:
        raise ValueError('The file is larger than 5 MB.')
    content = uploaded_file.read(MAX_IMPORT_BYTES + 1)
    if not content:
        raise ValueError('Uploaded file is empty.')
    if len(content) > MAX_IMPORT_BYTES:
        raise ValueError('The file is larger than 5 MB.')

    if name.endswith('.csv'):
        text = content.decode('utf-8-sig', errors='replace')
        rows = []
        for row in csv.reader(io.StringIO(text)):
            rows.append(row)
            if len(rows) > MAX_IMPORT_ROWS + 1:
                raise ValueError(f'The file has more than {MAX_IMPORT_ROWS:,} rows.')
    else:
        rows = _xlsx_rows(content, sheet_name)

    if not rows:
        raise ValueError('Spreadsheet contains no rows.')
    headers = [norm_header(h) for h in rows[0]]
    if not any(headers):
        raise ValueError('First row must contain column headers.')

    parsed = []
    for idx, raw_row in enumerate(rows[1:], start=2):
        if not any(cell is not None and str(cell).strip() != '' for cell in raw_row):
            continue
        row_dict = {headers[i]: (raw_row[i] if i < len(raw_row) else None) for i in range(len(headers)) if headers[i]}
        parsed.append((idx, row_dict))
    return parsed


def styled_workbook(
    sheet_name: str,
    headers: list[str],
    sample_rows: list[list],
    instructions: list[tuple[str, str]],
) -> bytes:
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    fill = PatternFill('solid', fgColor='1A3A6E')
    font = Font(bold=True, color='FFFFFF', size=10)
    ws.row_dimensions[1].height = 28
    for col, title in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=title)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        ws.column_dimensions[cell.column_letter].width = max(16, min(28, len(title) + 4))
    for r_idx, row in enumerate(sample_rows, start=2):
        for c_idx, val in enumerate(row, start=1):
            ws.cell(row=r_idx, column=c_idx, value=val)
    ws.freeze_panes = 'A2'

    guide = wb.create_sheet('Instructions')
    guide.cell(row=1, column=1, value='Column').font = Font(bold=True)
    guide.cell(row=1, column=2, value='Rule / Allowed Values').font = Font(bold=True)
    guide.column_dimensions['A'].width = 28
    guide.column_dimensions['B'].width = 72
    for idx, (col_name, rule) in enumerate(instructions, start=2):
        guide.cell(row=idx, column=1, value=col_name)
        guide.cell(row=idx, column=2, value=rule)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _xlsx_rows(content: bytes, sheet_name: str | None = None) -> list[list]:
    import zipfile

    import openpyxl
    from openpyxl.utils.exceptions import InvalidFileException
    try:
        workbook = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError) as exc:
        raise ValueError('This is not a readable .xlsx file. Download the template and fill that in.') from exc
    try:
        rows = []
        sheet = workbook[sheet_name] if sheet_name in workbook.sheetnames else workbook.active
        for row in sheet.iter_rows(values_only=True):
            rows.append(list(row))
            if len(rows) > MAX_IMPORT_ROWS + 1:
                raise ValueError(f'The file has more than {MAX_IMPORT_ROWS:,} rows.')
        return rows
    finally:
        workbook.close()

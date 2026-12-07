"""
Phase 9: review PDFs.
  - Employee copy (`for_admin=False`): the decision only, the same facts the employee sees on screen. Never anyone's input.
  - Admin copy: the decision, every input (who gave it, rating, comment, answers), what was shared with whom, and the timeline.
The company name comes from the Company record (never hard-coded).
"""
from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.performance.models_cases import OUTCOME_CHOICES, RATING_LABELS

OUTCOME_LABELS = dict(OUTCOME_CHOICES)
BRAND = colors.HexColor('#5D36FF')


def _styles() -> dict:
    base = getSampleStyleSheet()['Normal']
    return {
        'company': ParagraphStyle('c', parent=base, fontName='Helvetica-Bold', fontSize=15, leading=19, textColor=BRAND),
        'title': ParagraphStyle('t', parent=base, fontName='Helvetica-Bold', fontSize=12.5, leading=16, spaceBefore=6),
        'h': ParagraphStyle('h', parent=base, fontName='Helvetica-Bold', fontSize=10.5, leading=14, spaceBefore=10, spaceAfter=4),
        'body': ParagraphStyle('b', parent=base, fontSize=9.5, leading=13),
        'muted': ParagraphStyle('m', parent=base, fontSize=8.5, leading=11, textColor=colors.HexColor('#6b7183')),
    }


def _p(text, style) -> Paragraph:
    return Paragraph(escape(str(text or '—')).replace('\n', '<br/>'), style)


def _facts_table(rows: list[tuple[str, str]], styles: dict) -> Table:
    table = Table([[_p(label, styles['muted']), _p(value, styles['body'])] for label, value in rows], colWidths=[45 * mm, 125 * mm])
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LINEBELOW', (0, 0), (-1, -1), 0.3, colors.HexColor('#e8eaf1')),
                               ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]))
    return table


def _decision_rows(case) -> list[tuple[str, str]]:
    decision = case.decision
    payload = decision.payload or {}
    rows = [('Review', f'{case.number} · {case.title}'), ('Employee', f'{case.employee.full_name} ({case.employee.employee_id})'),
            ('Outcome', OUTCOME_LABELS.get(decision.outcome, decision.outcome))]
    if decision.rating:
        rows.append(('Rating', f'{decision.rating} / 5 · {RATING_LABELS.get(decision.rating, "")}'))
    if decision.effective_date:
        rows.append(('Effective from', decision.effective_date.strftime('%d %b %Y')))
    if payload.get('action_status') == 'applied' and payload.get('annual_ctc'):
        rows.append(('New annual CTC', f'Rs {int(float(payload["annual_ctc"])):,}'))
    if payload.get('action_status') == 'applied' and payload.get('position_title'):
        rows.append(('New position', payload['position_title']))
    rows.append(('Note', decision.note))
    return rows


def _admin_sections(case, styles: dict) -> list:
    story = [_p('Inputs (Admin only)', styles['h'])]
    requests = case.requests.select_related('person').prefetch_related('shares_received__source__person').order_by('step_no')
    if not requests:
        story.append(_p('No one was asked for input.', styles['muted']))
    for request in requests:
        shared = ', '.join(share.source.person.full_name + (' (name hidden)' if share.hide_author else '')
                           for share in request.shares_received.all()) or 'nothing'
        rows = [('Step', f'{request.step_no} · {request.person.full_name} ({request.get_role_display()})'),
                ('Status', request.get_status_display()), ('Shown to them', shared)]
        if request.rating:
            rows.append(('Rating', f'{request.rating} / 5 · {RATING_LABELS.get(request.rating, "")}'))
        rows.append(('Comment', request.comment))
        for question in request.questions or []:
            rows.append((question.get('text', '')[:60], str((request.answers or {}).get(question.get('id'), '—'))))
        story += [_facts_table(rows, styles), Spacer(1, 4)]
    story.append(_p('Timeline', styles['h']))
    for event in case.events.all():
        story.append(_p(f'{event.created_at:%d %b %Y %H:%M} — {event.text}', styles['body']))
    return story


def review_pdf(case, *, for_admin: bool) -> bytes:
    from apps.accounts.models import Company
    company = Company.objects.first()
    styles = _styles()
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                                 title=f'{case.number} review result')
    story = [_p(company.company_name if company else '', styles['company']),
             _p('Review result' if not for_admin else 'Review case report — Admin copy (confidential)', styles['title']),
             Spacer(1, 6), _facts_table(_decision_rows(case), styles)]
    if for_admin:
        story += _admin_sections(case, styles)
    story += [Spacer(1, 10), _p(f'Decided by {case.decision.decided_by.full_name if case.decision.decided_by else "Admin"} on '
                                f'{case.decision.decided_at:%d %b %Y}.', styles['muted'])]
    document.build(story)
    return buffer.getvalue()

"""Company review cycles (Admin only): create, scope rules, preview, launch, pause / resume / stop / close, decision board."""
import logging
from datetime import date

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.pagination import paginate, paginated_data
from core.responses import error, success

from ..models_cases import RATING_LABELS, ReviewCase
from ..models_cycles import CYCLE_DRAFT, RULE_KIND_CHOICES, CaseCycle, CycleScopeRule
from ..services_case_cycles import launch, preview, progress, set_status
from ..services_cases import CaseError, has_company_review_scope
from .cases import DENIED

logger = logging.getLogger(__name__)
RULE_KINDS = dict(RULE_KIND_CHOICES)


def _date(value, label: str, *, required: bool):
    if value in (None, ''):
        if required:
            raise CaseError(f'Choose the {label}.')
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise CaseError(f'The {label} must be a date.') from exc


def _cycle_data(cycle: CaseCycle) -> dict:
    return {
        'id': str(cycle.pk), 'name': cycle.name, 'status': cycle.status, 'status_label': cycle.get_status_display(),
        'period_start': cycle.period_start.isoformat(), 'period_end': cycle.period_end.isoformat(),
        'due_date': cycle.due_date.isoformat() if cycle.due_date else None, 'exclude_probation': cycle.exclude_probation,
        'exclude_on_notice': cycle.exclude_on_notice, 'joined_before': cycle.joined_before.isoformat() if cycle.joined_before else None,
        'status_reason': cycle.status_reason, 'progress': progress(cycle),
        'rules': [{'id': str(rule.pk), 'kind': rule.kind, 'kind_label': RULE_KINDS.get(rule.kind, rule.kind), 'value': rule.value,
                   'label': rule.label, 'is_exclude': rule.is_exclude} for rule in cycle.rules.all()],
    }


def _admin_cycle(request, pk):
    if not has_company_review_scope(request.user):  # a cycle opens reviews across every branch
        return None, error(DENIED, http_status=403)
    cycle = CaseCycle.objects.filter(pk=pk).first()
    return (cycle, None) if cycle else (None, error('Cycle not found.', http_status=404))


class CycleListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not has_company_review_scope(request.user):
            return error(DENIED, http_status=403)
        page, paginator = paginate(CaseCycle.objects.all(), request)
        return success('Cycles retrieved.', paginated_data(paginator, page, [_cycle_data(cycle) for cycle in page]))

    def post(self, request):
        if not has_company_review_scope(request.user):
            return error(DENIED, http_status=403)
        try:
            name = str(request.data.get('name') or '').strip()[:150]
            if not name:
                raise CaseError('Give the cycle a name.')
            start = _date(request.data.get('period_start'), 'period start', required=True)
            end = _date(request.data.get('period_end'), 'period end', required=True)
            if end < start:
                raise CaseError('The period must end after it starts.')
            cycle = CaseCycle.objects.create(
                name=name, period_start=start, period_end=end, due_date=_date(request.data.get('due_date'), 'decide-by date', required=False),
                joined_before=_date(request.data.get('joined_before'), 'joined-before date', required=False),
                exclude_probation=request.data.get('exclude_probation', True) is not False,
                exclude_on_notice=request.data.get('exclude_on_notice', True) is not False, created_by=request.user)
        except CaseError as exc:
            return error(exc.message)
        return success('Cycle created.', _cycle_data(cycle), http_status=201)


class CycleDetailView(APIView):
    """GET — the cycle with its rules and progress; before launch also the preview list."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        cycle, refusal = _admin_cycle(request, pk)
        if refusal:
            return refusal
        return success('Cycle retrieved.', {**_cycle_data(cycle), 'preview': preview(cycle) if cycle.status == CYCLE_DRAFT else None})


class CycleRulesView(APIView):
    """POST {kind, value, label, is_exclude} — add a rule; DELETE ?rule=<id> — remove one. Draft cycles only."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        cycle, refusal = _admin_cycle(request, pk)
        if refusal:
            return refusal
        if cycle.status != CYCLE_DRAFT:
            return error('Rules can only change before the cycle is launched.')
        kind = str(request.data.get('kind') or '')
        value = str(request.data.get('value') or '').strip()[:100]
        if kind not in RULE_KINDS or (kind != 'company' and not value):
            return error('Choose what the rule covers.')
        CycleScopeRule.objects.create(cycle=cycle, kind=kind, value=value, label=str(request.data.get('label') or '')[:200],
                                      is_exclude=bool(request.data.get('is_exclude')))
        return success('Rule added.', {**_cycle_data(cycle), 'preview': preview(cycle)})

    def delete(self, request, pk):
        cycle, refusal = _admin_cycle(request, pk)
        if refusal:
            return refusal
        if cycle.status != CYCLE_DRAFT:
            return error('Rules can only change before the cycle is launched.')
        cycle.rules.filter(pk=request.query_params.get('rule')).delete()
        return success('Rule removed.', {**_cycle_data(cycle), 'preview': preview(cycle)})


class CycleActionView(APIView):
    """POST {action: launch | pause | resume | stop | close, reason}."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        cycle, refusal = _admin_cycle(request, pk)
        if refusal:
            return refusal
        action = str(request.data.get('action') or '')
        try:
            if action == 'launch':
                result = launch(cycle, actor=request.user)
                return success(f'Cycle launched: {result["opened"]} review(s) opened.', {**_cycle_data(cycle), 'launch': result})
            set_status(cycle, actor=request.user, action=action, reason=str(request.data.get('reason') or ''))
        except CaseError as exc:
            return error(exc.message, http_status=exc.http_status)
        return success(f'Cycle {cycle.get_status_display().lower()}.', _cycle_data(cycle))


class CycleBoardView(APIView):
    """GET ?status=&branch= — the decision board: every review in the cycle with its inputs and decision."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        cycle, refusal = _admin_cycle(request, pk)
        if refusal:
            return refusal
        cases = ReviewCase.objects.filter(cycle=cycle).select_related('employee', 'decision').order_by('employee__full_name')
        if request.query_params.get('status'):
            cases = cases.filter(status=request.query_params['status'])
        if request.query_params.get('branch'):
            cases = cases.filter(employee__branch=request.query_params['branch'])
        page, paginator = paginate(cases, request, default_page_size=50)
        rows = []
        for case in page:
            decision = getattr(case, 'decision', None)
            rows.append({'id': str(case.pk), 'number': case.number, 'status': case.status,
                         'employee': {'name': case.employee.full_name, 'employee_id': case.employee.employee_id,
                                      'branch': case.employee.branch or '', 'designation': case.employee.designation or ''},
                         'received': case.requests.filter(status='submitted').count(),
                         'waiting': case.requests.filter(status='waiting').count(),
                         'rating': decision.rating if decision else None,
                         'rating_label': RATING_LABELS.get(decision.rating, '') if decision else '',
                         'outcome': decision.outcome if decision else None,
                         'shared': bool(decision and decision.shared_at)})
        return success('Decision board.', paginated_data(paginator, page, rows))

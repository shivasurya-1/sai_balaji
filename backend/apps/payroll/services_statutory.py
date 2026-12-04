"""
Effective-dated statutory rate resolution & revision tracking.

Reuses the existing StatutoryScheme + StatutoryRate tables (models_statutory_scheme.py)
so zero redundant tables are created. When no effective-dated StatutoryRate row exists
for a state on a cycle's date, falls back seamlessly to the live StatutoryConfig row.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q

from apps.payroll.models import StatutoryConfig
from apps.payroll.models_statutory_scheme import StatutoryRate, StatutoryScheme


class EffectiveStatutoryProxy:
    """Lightweight read-only view of StatutoryConfig overlaid with effective-dated StatutoryRate rows."""

    def __init__(self, base: StatutoryConfig, pt_params: dict | None, esi_params: dict | None, lwf_params: dict | None):
        self.id = base.id
        self.state = base.state
        self.state_id = base.state_id

        self.pt_applicable = pt_params.get('pt_applicable', base.pt_applicable) if pt_params else base.pt_applicable
        self.pt_slabs = pt_params.get('pt_slabs', base.pt_slabs) if pt_params else base.pt_slabs

        if esi_params:
            self.esi_applicable = esi_params.get('esi_applicable', base.esi_applicable)
            self.esi_wage_ceiling = Decimal(str(esi_params.get('esi_wage_ceiling', base.esi_wage_ceiling)))
            raw_pwd = esi_params.get('esi_pwd_wage_ceiling', base.esi_pwd_wage_ceiling)
            self.esi_pwd_wage_ceiling = Decimal(str(raw_pwd)) if raw_pwd not in (None, '') else None
            self.esi_employee_rate = Decimal(str(esi_params.get('esi_employee_rate', base.esi_employee_rate)))
            self.esi_employer_rate = Decimal(str(esi_params.get('esi_employer_rate', base.esi_employer_rate)))
            self.esi_daily_wage_exemption_threshold = Decimal(str(
                esi_params.get('esi_daily_wage_exemption_threshold', base.esi_daily_wage_exemption_threshold)
            ))
        else:
            self.esi_applicable = base.esi_applicable
            self.esi_wage_ceiling = base.esi_wage_ceiling
            self.esi_pwd_wage_ceiling = base.esi_pwd_wage_ceiling
            self.esi_employee_rate = base.esi_employee_rate
            self.esi_employer_rate = base.esi_employer_rate
            self.esi_daily_wage_exemption_threshold = base.esi_daily_wage_exemption_threshold

        if lwf_params:
            self.lwf_applicable = lwf_params.get('lwf_applicable', base.lwf_applicable)
            self.lwf_employee_amount = Decimal(str(lwf_params.get('lwf_employee_amount', base.lwf_employee_amount)))
            self.lwf_employer_amount = Decimal(str(lwf_params.get('lwf_employer_amount', base.lwf_employer_amount)))
            self.lwf_frequency = lwf_params.get('lwf_frequency', base.lwf_frequency)
            self.lwf_due_months = lwf_params.get('lwf_due_months', base.lwf_due_months)
        else:
            self.lwf_applicable = base.lwf_applicable
            self.lwf_employee_amount = base.lwf_employee_amount
            self.lwf_employer_amount = base.lwf_employer_amount
            self.lwf_frequency = base.lwf_frequency
            self.lwf_due_months = base.lwf_due_months

    def compute_pt(self, monthly_gross):
        return self.compute_pt_for_cycle(monthly_gross)

    def compute_pt_for_cycle(self, monthly_gross, cycle_month=None, gender=None):
        return StatutoryConfig.compute_pt_for_cycle(self, monthly_gross, cycle_month=cycle_month, gender=gender)


def _latest_rate_for(state_id, scheme_code: str, as_of_date: date):
    return (
        StatutoryRate.objects
        .filter(
            state_id=state_id,
            scheme__code=scheme_code,
            is_active=True,
            effective_from__lte=as_of_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=as_of_date))
        .order_by('-effective_from', '-created_at')
        .first()
    )


def resolve_effective_statutory(base: StatutoryConfig | None, as_of_date: date | None):
    """Overlay effective-dated StatutoryRate snapshots on base if any exist for as_of_date; else return base unchanged."""
    if base is None or as_of_date is None or not getattr(base, 'state_id', None):
        return base
    pt_row = _latest_rate_for(base.state_id, StatutoryScheme.CODE_PT, as_of_date)
    esi_row = _latest_rate_for(base.state_id, StatutoryScheme.CODE_ESI, as_of_date)
    lwf_row = _latest_rate_for(base.state_id, StatutoryScheme.CODE_LWF, as_of_date)
    if not (pt_row or esi_row or lwf_row):
        return base
    return EffectiveStatutoryProxy(
        base,
        pt_row.parameters if pt_row else None,
        esi_row.parameters if esi_row else None,
        lwf_row.parameters if lwf_row else None,
    )


def _ensure_scheme(code: str, name: str) -> StatutoryScheme:
    scheme, _ = StatutoryScheme.objects.get_or_create(code=code, defaults={'name': name})
    return scheme


def _upsert_scheme_rate(
    scheme: StatutoryScheme,
    state,
    parameters: dict,
    effective_from: date,
    source_citation: str,
    change_note: str,
    user,
) -> StatutoryRate:
    prev = (
        StatutoryRate.objects
        .filter(scheme=scheme, state=state, is_active=True, effective_from__lt=effective_from)
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=effective_from))
        .order_by('-effective_from')
        .first()
    )
    if prev is not None:
        prev.effective_to = effective_from - timedelta(days=1)
        prev.save(update_fields=['effective_to', 'updated_at'])

    rate, _ = StatutoryRate.objects.update_or_create(
        scheme=scheme,
        state=state,
        effective_from=effective_from,
        defaults={
            'parameters': parameters,
            'source_citation': source_citation[:200],
            'change_note': change_note[:255],
            'verified_on': date.today(),
            'verified_by': user,
            'is_active': True,
        },
    )
    return rate


@transaction.atomic
def record_statutory_revision(
    config: StatutoryConfig,
    validated_data: dict,
    effective_from: date,
    source_citation: str = '',
    change_note: str = '',
    user=None,
) -> list[StatutoryRate]:
    """Save an effective-dated statutory revision in StatutoryRate and sync StatutoryConfig when effective_from <= today."""
    merged = {
        'pt_applicable': validated_data.get('pt_applicable', config.pt_applicable),
        'pt_slabs': validated_data.get('pt_slabs', config.pt_slabs),
        'esi_applicable': validated_data.get('esi_applicable', config.esi_applicable),
        'esi_wage_ceiling': str(validated_data.get('esi_wage_ceiling', config.esi_wage_ceiling)),
        'esi_pwd_wage_ceiling': (
            str(validated_data['esi_pwd_wage_ceiling'])
            if validated_data.get('esi_pwd_wage_ceiling') is not None
            else (str(config.esi_pwd_wage_ceiling) if 'esi_pwd_wage_ceiling' not in validated_data and config.esi_pwd_wage_ceiling is not None else None)
        ),
        'esi_employee_rate': str(validated_data.get('esi_employee_rate', config.esi_employee_rate)),
        'esi_employer_rate': str(validated_data.get('esi_employer_rate', config.esi_employer_rate)),
        'esi_daily_wage_exemption_threshold': str(
            validated_data.get('esi_daily_wage_exemption_threshold', config.esi_daily_wage_exemption_threshold)
        ),
        'lwf_applicable': validated_data.get('lwf_applicable', config.lwf_applicable),
        'lwf_employee_amount': str(validated_data.get('lwf_employee_amount', config.lwf_employee_amount)),
        'lwf_employer_amount': str(validated_data.get('lwf_employer_amount', config.lwf_employer_amount)),
        'lwf_frequency': validated_data.get('lwf_frequency', config.lwf_frequency),
        'lwf_due_months': validated_data.get('lwf_due_months', config.lwf_due_months),
    }

    pt_scheme = _ensure_scheme(StatutoryScheme.CODE_PT, 'Professional Tax')
    esi_scheme = _ensure_scheme(StatutoryScheme.CODE_ESI, 'Employee State Insurance')
    lwf_scheme = _ensure_scheme(StatutoryScheme.CODE_LWF, 'Labour Welfare Fund')

    created = [
        _upsert_scheme_rate(
            pt_scheme, config.state,
            {'pt_applicable': merged['pt_applicable'], 'pt_slabs': merged['pt_slabs']},
            effective_from, source_citation, change_note, user,
        ),
        _upsert_scheme_rate(
            esi_scheme, config.state,
            {
                'esi_applicable': merged['esi_applicable'],
                'esi_wage_ceiling': merged['esi_wage_ceiling'],
                'esi_pwd_wage_ceiling': merged['esi_pwd_wage_ceiling'],
                'esi_employee_rate': merged['esi_employee_rate'],
                'esi_employer_rate': merged['esi_employer_rate'],
                'esi_daily_wage_exemption_threshold': merged['esi_daily_wage_exemption_threshold'],
            },
            effective_from, source_citation, change_note, user,
        ),
        _upsert_scheme_rate(
            lwf_scheme, config.state,
            {
                'lwf_applicable': merged['lwf_applicable'],
                'lwf_employee_amount': merged['lwf_employee_amount'],
                'lwf_employer_amount': merged['lwf_employer_amount'],
                'lwf_frequency': merged['lwf_frequency'],
                'lwf_due_months': merged['lwf_due_months'],
            },
            effective_from, source_citation, change_note, user,
        ),
    ]

    if effective_from <= date.today():
        for field, value in validated_data.items():
            if hasattr(config, field):
                setattr(config, field, value)
        config.save()

    return created


def list_statutory_revisions(config: StatutoryConfig) -> list[dict]:
    """Return chronological state statutory revisions grouped by effective_from date."""
    rates = (
        StatutoryRate.objects
        .filter(state_id=config.state_id, is_active=True, scheme__code__in=[
            StatutoryScheme.CODE_PT, StatutoryScheme.CODE_ESI, StatutoryScheme.CODE_LWF,
        ])
        .select_related('scheme', 'verified_by')
        .order_by('-effective_from', 'scheme__code')
    )
    grouped: dict = {}
    for rate in rates:
        key = rate.effective_from.isoformat() if rate.effective_from else 'initial'
        entry = grouped.setdefault(key, {
            'effective_from': rate.effective_from.isoformat() if rate.effective_from else None,
            'effective_to': rate.effective_to.isoformat() if rate.effective_to else None,
            'source_citation': rate.source_citation,
            'change_note': rate.change_note,
            'verified_on': rate.verified_on.isoformat() if rate.verified_on else None,
            'verified_by_name': rate.verified_by.full_name if rate.verified_by else '',
            'schemes': {},
        })
        entry['schemes'][rate.scheme.code] = rate.parameters
        if rate.source_citation and not entry['source_citation']:
            entry['source_citation'] = rate.source_citation
        if rate.change_note and not entry['change_note']:
            entry['change_note'] = rate.change_note
    return list(grouped.values())

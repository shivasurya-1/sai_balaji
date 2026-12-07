"""Views for editable Income Tax (TDS) slabs, FY cloning, section caps, and live tax preview."""
import logging
from decimal import Decimal, InvalidOperation
from types import SimpleNamespace

from django.core.management import call_command
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.payroll.models_tax_year import TaxSection, TaxYearConfig
from apps.payroll.serializers_tax_config import TaxSectionSerializer, TaxYearConfigSerializer
from apps.payroll.services_income_tax import (
    _capped_old_regime_deductions,
    _round,
    estimate_annual_tax,
    load_active_section_caps,
    load_tax_config_for_fy,
)
from core.permissions import has_perm as _has_perm
from core.responses import error, first_error, success

logger = logging.getLogger(__name__)


class TaxConfigListView(APIView):
    """GET /api/payroll/tax-config/ — list all FY tax configs and Old-Regime section caps."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not _has_perm(request.user, 'payroll.view'):
            return error('You do not have permission to view the income tax configuration.', http_status=403)
        # First visit on a new installation: fill in the default slabs. Only someone who may edit them triggers that write.
        if not TaxYearConfig.objects.exists() and _has_perm(request.user, 'payroll.edit'):
            call_command('seed_tax_year_config')
        configs = TaxYearConfig.objects.select_related('regime', 'updated_by').order_by('-financial_year_start', 'regime__code')
        sections = TaxSection.objects.all().order_by('code')
        years = sorted({c.financial_year_start for c in configs}, reverse=True)
        return success('Income tax configuration retrieved.', {
            'financial_years': years,
            'configs': TaxYearConfigSerializer(configs, many=True).data,
            'sections': TaxSectionSerializer(sections, many=True).data,
        })


class TaxConfigDetailView(APIView):
    """PUT /api/payroll/tax-config/<pk>/ — update slabs, standard deduction, rebate, cess, or surcharge."""

    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        if not _has_perm(request.user, 'payroll.edit'):
            return error('Only HR admin can update income tax configuration.', http_status=403)
        config = get_object_or_404(TaxYearConfig.objects.select_related('regime'), pk=pk)
        serializer = TaxYearConfigSerializer(config, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        updated = serializer.save(updated_by=request.user)
        logger.info('TaxYearConfig %s updated by %s', updated, request.user.email)
        return success('Income tax configuration updated.', TaxYearConfigSerializer(updated).data)


class TaxConfigCopyYearView(APIView):
    """POST /api/payroll/tax-config/copy-year/ — clone an existing FY into a new FY (e.g. prepare next Budget year)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not _has_perm(request.user, 'payroll.edit'):
            return error('Only HR admin can create a new financial year tax config.', http_status=403)
        try:
            source_fy = int(request.data.get('source_financial_year_start'))
            target_fy = int(request.data.get('target_financial_year_start'))
        except (TypeError, ValueError):
            return error('source_financial_year_start and target_financial_year_start must be valid years.')
        if target_fy < 2020 or target_fy > 2100:
            return error('target_financial_year_start must be between 2020 and 2100.')
        if TaxYearConfig.objects.filter(financial_year_start=target_fy).exists():
            return error(f'FY {target_fy}-{str(target_fy + 1)[2:]} already exists.')

        source_rows = list(TaxYearConfig.objects.filter(financial_year_start=source_fy).select_related('regime'))
        if not source_rows:
            return error(f'No source configuration found for FY {source_fy}-{str(source_fy + 1)[2:]}.', http_status=404)

        created = []
        with transaction.atomic():
            for row in source_rows:
                created.append(TaxYearConfig.objects.create(
                    regime=row.regime,
                    financial_year_start=target_fy,
                    slabs=list(row.slabs),
                    rebate_threshold=row.rebate_threshold,
                    standard_deduction=row.standard_deduction,
                    cess_rate=row.cess_rate,
                    surcharge_slabs=list(row.surcharge_slabs or []),
                    source_citation=f'Cloned from FY {source_fy}-{str(source_fy + 1)[2:]} — verify against Finance Act',
                    is_default=row.is_default,
                    updated_by=request.user,
                ))
        logger.info('TaxYearConfig cloned FY%s -> FY%s by %s', source_fy, target_fy, request.user.email)
        return success(
            f'Created FY {target_fy}-{str(target_fy + 1)[2:]} tax configuration.',
            TaxYearConfigSerializer(created, many=True).data,
            http_status=201,
        )


class TaxSectionDetailView(APIView):
    """PUT /api/payroll/tax-sections/<pk>/ — update an Old-Regime deduction cap (80C, 80D, 80CCD1B)."""

    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        if not _has_perm(request.user, 'payroll.edit'):
            return error('Only HR admin can update tax section caps.', http_status=403)
        section = get_object_or_404(TaxSection, pk=pk)
        serializer = TaxSectionSerializer(section, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        updated = serializer.save()
        logger.info('TaxSection %s updated by %s', updated.code, request.user.email)
        return success('Tax section updated.', TaxSectionSerializer(updated).data)


class TaxConfigPreviewView(APIView):
    """POST /api/payroll/tax-config/preview/ — test annual tax and monthly TDS for any salary before saving."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not _has_perm(request.user, 'payroll.view'):
            return error('You do not have permission to preview income tax.', http_status=403)
        try:
            annual_gross = Decimal(str(request.data.get('annual_gross', 0)))
        except (InvalidOperation, TypeError, ValueError):
            return error('annual_gross must be a valid number.')
        if annual_gross < 0:
            return error('annual_gross cannot be negative.')

        regime = str(request.data.get('regime', 'new')).lower()
        if regime not in ('new', 'old'):
            return error('regime must be "new" or "old".')

        fy_raw = request.data.get('financial_year_start')
        override_cfg = request.data.get('config')
        tax_config = None
        if isinstance(override_cfg, dict):
            ser = TaxYearConfigSerializer(data=override_cfg, partial=True)
            if not ser.is_valid():
                return error(first_error(ser.errors))
            try:
                tax_config = SimpleNamespace(
                    slabs=ser.validated_data.get('slabs', override_cfg.get('slabs', [])),
                    rebate_threshold=Decimal(str(override_cfg.get('rebate_threshold', 0))),
                    standard_deduction=Decimal(str(override_cfg.get('standard_deduction', 0))),
                    cess_rate=Decimal(str(override_cfg.get('cess_rate', '0.04'))),
                    surcharge_slabs=ser.validated_data.get('surcharge_slabs', []),
                )
            except (InvalidOperation, TypeError, ValueError):
                return error('Rebate threshold, standard deduction and cess rate must be numbers.')
        elif fy_raw:
            try:
                tax_config = load_tax_config_for_fy(regime, int(fy_raw))
            except (TypeError, ValueError):
                return error('financial_year_start must be an integer year.')

        declared = request.data.get('declared_investments') or {}
        deductions = _capped_old_regime_deductions(declared, section_caps=load_active_section_caps()) if regime == 'old' else Decimal('0')
        net_before_std = max(Decimal('0'), annual_gross - deductions)
        annual_tax = estimate_annual_tax(net_before_std, regime, tax_config=tax_config)
        monthly_tds = _round(annual_tax / 12)
        eff_rate = _round((annual_tax / annual_gross) * Decimal('100')) if annual_gross > 0 else Decimal('0.00')
        return success('Tax preview computed.', {
            'annual_gross': str(_round(annual_gross)),
            'old_regime_deductions': str(_round(deductions)),
            'annual_tax': str(annual_tax),
            'monthly_tds': str(monthly_tds),
            'effective_rate_pct': str(eff_rate),
        })

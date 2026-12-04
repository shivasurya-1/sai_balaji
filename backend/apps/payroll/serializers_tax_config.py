"""Serializers for editable Income Tax (TDS) year configs and section caps."""
from decimal import Decimal, InvalidOperation

from rest_framework import serializers

from apps.payroll.models_tax_year import TaxSection, TaxYearConfig


def _as_decimal(val, field_label: str) -> Decimal:
    try:
        dec = Decimal(str(val))
    except (InvalidOperation, TypeError, ValueError):
        raise serializers.ValidationError(f'{field_label} must be a valid number.')
    if dec < 0:
        raise serializers.ValidationError(f'{field_label} cannot be negative.')
    return dec


class TaxYearConfigSerializer(serializers.ModelSerializer):
    regime_code = serializers.CharField(source='regime.code', read_only=True)
    regime_name = serializers.SerializerMethodField()
    financial_year_label = serializers.SerializerMethodField()
    updated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = TaxYearConfig
        fields = [
            'id',
            'regime',
            'regime_code',
            'regime_name',
            'financial_year_start',
            'financial_year_label',
            'slabs',
            'rebate_threshold',
            'standard_deduction',
            'cess_rate',
            'surcharge_slabs',
            'source_citation',
            'is_default',
            'updated_by_name',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'regime', 'regime_code', 'financial_year_start', 'created_at', 'updated_at']

    def get_regime_name(self, obj):
        return obj.regime.get_code_display()

    def get_financial_year_label(self, obj):
        return f'FY {obj.financial_year_start}-{str(obj.financial_year_start + 1)[2:]}'

    def get_updated_by_name(self, obj):
        return obj.updated_by.full_name if obj.updated_by_id else ''

    def validate_rebate_threshold(self, value):
        if value < 0:
            raise serializers.ValidationError('Rebate threshold cannot be negative.')
        return value

    def validate_standard_deduction(self, value):
        if value < 0:
            raise serializers.ValidationError('Standard deduction cannot be negative.')
        return value

    def validate_cess_rate(self, value):
        if not (Decimal('0') <= value <= Decimal('1')):
            raise serializers.ValidationError('Cess rate must be between 0 and 1 (e.g. 0.04 for 4%).')
        return value

    def validate_slabs(self, value):
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError('At least one tax slab is required.')
        prev_start = None
        cleaned = []
        for idx, row in enumerate(value, start=1):
            if not isinstance(row, dict):
                raise serializers.ValidationError(f'Slab {idx} must be an object with start, end, and rate.')
            start = _as_decimal(row.get('start'), f'Slab {idx} start')
            end_raw = row.get('end')
            end = _as_decimal(end_raw, f'Slab {idx} end') if end_raw not in (None, '') else None
            if end is not None and end <= start:
                raise serializers.ValidationError(f'Slab {idx}: end must be greater than start.')
            rate = _as_decimal(row.get('rate'), f'Slab {idx} rate')
            if rate > Decimal('1'):
                raise serializers.ValidationError(f'Slab {idx}: rate must be between 0 and 1 (e.g. 0.05 for 5%).')
            if prev_start is not None and start < prev_start:
                raise serializers.ValidationError('Tax slabs must be ordered by ascending start income.')
            prev_start = start
            cleaned.append({'start': str(start), 'end': str(end) if end is not None else None, 'rate': str(rate)})
        return cleaned

    def validate_surcharge_slabs(self, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise serializers.ValidationError('surcharge_slabs must be a list.')
        cleaned = []
        for idx, row in enumerate(value, start=1):
            if not isinstance(row, dict):
                raise serializers.ValidationError(f'Surcharge tier {idx} must be an object.')
            s_min = _as_decimal(row.get('min'), f'Surcharge tier {idx} min')
            s_max_raw = row.get('max')
            s_max = _as_decimal(s_max_raw, f'Surcharge tier {idx} max') if s_max_raw not in (None, '') else None
            if s_max is not None and s_max <= s_min:
                raise serializers.ValidationError(f'Surcharge tier {idx}: max must be greater than min.')
            s_rate = _as_decimal(row.get('rate'), f'Surcharge tier {idx} rate')
            if s_rate > Decimal('1'):
                raise serializers.ValidationError(f'Surcharge tier {idx}: rate must be between 0 and 1.')
            cleaned.append({'min': str(s_min), 'max': str(s_max) if s_max is not None else None, 'rate': str(s_rate)})
        return cleaned


class TaxSectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxSection
        fields = ['id', 'code', 'name', 'applicable_regime_codes', 'cap_amount', 'is_active']
        read_only_fields = ['id', 'code', 'applicable_regime_codes']

    def validate_cap_amount(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError('Section cap cannot be negative.')
        return value

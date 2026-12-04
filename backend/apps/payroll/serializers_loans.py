"""Loans and salary advances: read shapes for the HR screen and the create request."""
from decimal import Decimal

from rest_framework import serializers

from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanType


class LoanTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LoanType
        fields = ['id', 'code', 'name', 'interest_type', 'interest_rate', 'max_amount', 'max_tenure_months', 'is_active']


class LoanTypeWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = LoanType
        fields = ['code', 'name', 'interest_type', 'interest_rate', 'max_amount', 'max_tenure_months', 'is_active']

    def validate_code(self, value):
        cleaned = value.strip().upper().replace(' ', '_')
        if not cleaned:
            raise serializers.ValidationError('Code is required.')
        return cleaned

    def validate_interest_rate(self, value):
        if value < 0 or value > 100:
            raise serializers.ValidationError('Interest rate must be between 0 and 100.')
        return value

    def validate_max_amount(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError('Maximum amount must be greater than zero.')
        return value

    def validate_max_tenure_months(self, value):
        if value < 1 or value > 240:
            raise serializers.ValidationError('Maximum tenure must be between 1 and 240 months.')
        return value

    def validate(self, attrs):
        interest_type = attrs.get('interest_type', getattr(self.instance, 'interest_type', LoanType.INTEREST_NONE))
        if interest_type == LoanType.INTEREST_NONE:
            attrs['interest_rate'] = Decimal('0')
        return attrs


class LoanEmiSerializer(serializers.ModelSerializer):
    cycle_label = serializers.SerializerMethodField()

    class Meta:
        model = LoanEmiSchedule
        fields = ['id', 'installment_number', 'due_date', 'principal_component', 'interest_component', 'emi_amount',
                  'status', 'deducted_in_cycle', 'cycle_label']

    def get_cycle_label(self, row):
        cycle = row.deducted_in_cycle
        return f'{cycle.cycle_start:%d %b %Y} – {cycle.cycle_end:%d %b %Y}' if cycle else ''


class EmployeeLoanSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    loan_type_name = serializers.CharField(source='loan_type.name', read_only=True)
    loan_type_code = serializers.CharField(source='loan_type.code', read_only=True)
    interest_type = serializers.CharField(source='loan_type.interest_type', read_only=True)
    interest_rate = serializers.DecimalField(source='loan_type.interest_rate', max_digits=5, decimal_places=2, read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.full_name', read_only=True, default='')
    recovered_amount = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeLoan
        fields = ['id', 'employee', 'employee_name', 'employee_code', 'loan_type', 'loan_type_name', 'loan_type_code',
                  'interest_type', 'interest_rate', 'principal_amount', 'monthly_installment', 'tenure_months',
                  'disbursement_date', 'outstanding_balance', 'recovered_amount', 'status', 'notes',
                  'approved_by_name', 'created_at']

    def get_recovered_amount(self, loan):
        return loan.principal_amount - loan.outstanding_balance


class EmployeeLoanDetailSerializer(EmployeeLoanSerializer):
    schedule = LoanEmiSerializer(source='emi_schedule', many=True, read_only=True)

    class Meta(EmployeeLoanSerializer.Meta):
        fields = EmployeeLoanSerializer.Meta.fields + ['schedule']


class LoanCreateSerializer(serializers.Serializer):
    employee_code = serializers.CharField(max_length=50)
    loan_type = serializers.PrimaryKeyRelatedField(queryset=LoanType.objects.filter(is_active=True), required=False, allow_null=True)
    principal_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('1'))
    monthly_installment = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('1'), required=False, allow_null=True)
    tenure_months = serializers.IntegerField(min_value=1, max_value=240, required=False, allow_null=True)
    disbursement_date = serializers.DateField()
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')

    def validate(self, attrs):
        if not attrs.get('monthly_installment') and not attrs.get('tenure_months'):
            raise serializers.ValidationError('Give a monthly instalment or the number of months.')
        return attrs

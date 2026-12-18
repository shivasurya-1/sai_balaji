"""Loans and salary advances: read shapes for the HR screen and the create request."""
from decimal import Decimal

from rest_framework import serializers

from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanPayment, LoanType
from apps.payroll.services_loan_changes import cycle_lock_reason
from apps.payroll.services_loan_statement import loan_totals, pay_month_label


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
    # The month the payroll pays ('Dec 2026'), for the history of a flexible loan's recoveries.
    pay_month = serializers.SerializerMethodField()
    # Why HR cannot change this instalment any more ('' while they can).
    lock_reason = serializers.SerializerMethodField()

    class Meta:
        model = LoanEmiSchedule
        fields = ['id', 'installment_number', 'due_date', 'principal_component', 'interest_component', 'emi_amount',
                  'status', 'deducted_in_cycle', 'cycle_label', 'pay_month', 'original_amount', 'change_note', 'lock_reason']

    def get_lock_reason(self, row):
        if row.status not in (LoanEmiSchedule.STATUS_PENDING, LoanEmiSchedule.STATUS_SKIPPED):
            return 'Already settled.'
        return cycle_lock_reason(row.deducted_in_cycle) or ''

    def get_pay_month(self, row):
        return pay_month_label(row.deducted_in_cycle)

    def get_cycle_label(self, row):
        cycle = row.deducted_in_cycle
        return f'{cycle.cycle_start:%d %b %Y} – {cycle.cycle_end:%d %b %Y}' if cycle else ''


class LoanPaymentSerializer(serializers.ModelSerializer):
    method_label = serializers.SerializerMethodField()
    recorded_by_name = serializers.CharField(source='recorded_by.full_name', read_only=True, default='')

    class Meta:
        model = LoanPayment
        fields = ['id', 'amount', 'principal_component', 'interest_component', 'interest_waived', 'paid_on', 'method', 'method_label',
                  'reference_number', 'proof_name', 'notes', 'is_closing', 'recorded_by_name', 'voided_at', 'void_reason', 'created_at']

    def get_method_label(self, payment):
        return LoanPayment.METHODS.get(payment.method, payment.method)


class EmployeeLoanSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    loan_type_name = serializers.CharField(source='loan_type.name', read_only=True)
    loan_type_code = serializers.CharField(source='loan_type.code', read_only=True)
    interest_type = serializers.SerializerMethodField()
    interest_rate = serializers.SerializerMethodField()
    approved_by_name = serializers.CharField(source='approved_by.full_name', read_only=True, default='')
    recovered_amount = serializers.SerializerMethodField()
    # total payable, paid so far, balance still to pay, and months missed (principal and interest together)
    totals = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeLoan
        fields = ['id', 'employee', 'employee_name', 'employee_code', 'loan_type', 'loan_type_name', 'loan_type_code', 'repayment_mode',
                  'interest_type', 'interest_rate', 'principal_amount', 'monthly_installment', 'tenure_months',
                  'disbursement_date', 'first_due_date', 'closed_on', 'outstanding_balance', 'recovered_amount', 'totals', 'status', 'notes',
                  'approved_by_name', 'created_at']

    def get_interest_type(self, loan):
        return loan.interest[0]

    def get_interest_rate(self, loan):
        return f'{Decimal(loan.interest[1]):.2f}'

    def get_totals(self, loan):
        return {key: str(value) if isinstance(value, Decimal) else value for key, value in loan_totals(loan).items()}

    def get_recovered_amount(self, loan):
        return loan.principal_amount - loan.outstanding_balance


class EmployeeLoanDetailSerializer(EmployeeLoanSerializer):
    schedule = LoanEmiSerializer(source='emi_schedule', many=True, read_only=True)
    payments = LoanPaymentSerializer(many=True, read_only=True)

    class Meta(EmployeeLoanSerializer.Meta):
        fields = EmployeeLoanSerializer.Meta.fields + ['schedule', 'payments']


class LoanCreateSerializer(serializers.Serializer):
    employee_code = serializers.CharField(max_length=50)
    loan_type = serializers.PrimaryKeyRelatedField(queryset=LoanType.objects.filter(is_active=True), required=False, allow_null=True)
    principal_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('1'))
    monthly_installment = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('1'), required=False, allow_null=True)
    tenure_months = serializers.IntegerField(min_value=1, max_value=240, required=False, allow_null=True)
    disbursement_date = serializers.DateField()
    first_due_date = serializers.DateField(required=False, allow_null=True)
    # Leave out to use the loan type's interest.
    interest_type = serializers.ChoiceField(choices=LoanType.INTEREST_CHOICES, required=False, allow_null=True)
    interest_rate = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal('0'), max_value=Decimal('100'), required=False, allow_null=True)
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')

    # Without a monthly instalment or a number of months the loan is flexible: recovered as entered at each payroll run.

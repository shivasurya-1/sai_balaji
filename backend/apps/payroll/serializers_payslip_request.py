"""Payslip summary for employees (payslips on request) and payslip requests for employees and HR."""
from rest_framework import serializers

from apps.payroll.models import EmployeePayslip, PayslipRequest


def _period(payslip) -> str:
    return f'{payslip.cycle.cycle_start:%d %b %Y} – {payslip.cycle.cycle_end:%d %b %Y}'


class PayslipSummarySerializer(serializers.ModelSerializer):
    """What an employee sees for a month when payslips are issued on request: the month, their paid days and their request.
    No pay figures: those come only on the signed copy HR issues (owner decision, 15 Dec 2026)."""
    cycle_start = serializers.DateField(source='cycle.cycle_start', read_only=True)
    cycle_end = serializers.DateField(source='cycle.cycle_end', read_only=True)
    pay_date = serializers.DateField(source='cycle.pay_date', read_only=True)
    paid_days = serializers.SerializerMethodField()
    request = serializers.SerializerMethodField()

    class Meta:
        model = EmployeePayslip
        fields = ['id', 'cycle_start', 'cycle_end', 'pay_date', 'status', 'total_working_days', 'lop_days', 'paid_days',
                  'request']

    def get_paid_days(self, payslip):
        return payslip.total_working_days - payslip.lop_days

    def get_request(self, payslip):
        latest = self.context.get('latest_requests', {}).get(payslip.id)
        if latest is None:
            return None
        return {'id': str(latest.id), 'status': latest.status, 'decision_note': latest.decision_note,
                'has_file': bool(latest.signed_file)}


class PayslipRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    branch = serializers.CharField(source='employee.branch', read_only=True)
    period = serializers.SerializerMethodField()
    net_pay = serializers.DecimalField(source='payslip.net_pay', max_digits=12, decimal_places=2, read_only=True)
    decided_by_name = serializers.CharField(source='decided_by.full_name', read_only=True, default='')
    has_file = serializers.SerializerMethodField()

    class Meta:
        model = PayslipRequest
        fields = ['id', 'employee', 'employee_name', 'employee_code', 'branch', 'payslip', 'period', 'net_pay', 'reason',
                  'status', 'has_file', 'signed_file_name', 'decision_note', 'decided_by_name', 'decided_at', 'created_at']

    def get_period(self, row):
        return _period(row.payslip)

    def get_has_file(self, row):
        return bool(row.signed_file)


class MyPayslipRequestSerializer(PayslipRequestSerializer):
    """The employee's own request: the same, without the pay figure HR sees next to it."""
    net_pay = None

    class Meta(PayslipRequestSerializer.Meta):
        fields = [name for name in PayslipRequestSerializer.Meta.fields if name != 'net_pay']

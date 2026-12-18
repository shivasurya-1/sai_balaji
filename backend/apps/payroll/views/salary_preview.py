"""POST /api/payroll/salary-preview/ — one full month of pay for a monthly CTC, worked out by the real payroll engine
(apps.payroll.services_salary_preview). Feeds the Basic pay dialog, the Hire wizard's pay step and Salary Setup."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.permissions import has_perm as _has_perm
from core.responses import error, first_error, success
from apps.payroll.models import EmployeeSalaryConfig, SalaryStructure
from apps.payroll.services_salary_preview import preview_full_month

MAX_MONTHLY_CTC = Decimal('10000000')


class SalaryPreviewInputSerializer(serializers.Serializer):
    """monthly_ctc is the input; annual_ctc (÷ 12) is still accepted from older callers."""
    monthly_ctc = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    annual_ctc = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    salary_structure = serializers.UUIDField(required=False, allow_null=True)
    pf_mode = serializers.ChoiceField(choices=EmployeeSalaryConfig.PF_MODES, required=False,
                                      default=EmployeeSalaryConfig.PF_MODE_BRANCH)
    esi_mode = serializers.ChoiceField(choices=EmployeeSalaryConfig.ESI_MODES, required=False,
                                       default=EmployeeSalaryConfig.ESI_MODE_STATE)
    performance_hold = serializers.BooleanField(required=False, default=False)
    branch = serializers.IntegerField(required=False, allow_null=True)
    branch_name = serializers.CharField(required=False, allow_blank=True, max_length=200)
    employee = serializers.CharField(required=False, allow_blank=True, max_length=64)
    employment_type = serializers.CharField(required=False, allow_blank=True, max_length=100)

    def validate(self, attrs):
        monthly = attrs.get('monthly_ctc')
        if monthly is None and attrs.get('annual_ctc') is not None:
            monthly = attrs['annual_ctc'] / 12
        if monthly is None:
            raise serializers.ValidationError('Monthly CTC is required.')
        if monthly <= 0 or monthly > MAX_MONTHLY_CTC:
            raise serializers.ValidationError('Monthly CTC must be greater than 0.')
        attrs['monthly_ctc'] = monthly
        return attrs


def _resolve_branch(data, employee):
    from apps.branch.models import Branch
    queryset = Branch.objects.select_related('state', 'payroll_config__salary_structure')
    if data.get('branch'):
        found = queryset.filter(pk=data['branch']).first()
        if found is not None:
            return found
    name = data.get('branch_name') or (employee.branch if employee is not None else '')
    return queryset.filter(branch_name=name).first() if name else None


class SalaryPreviewView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        # employees.create: the Hire wizard (no employee yet). payroll.edit / payroll.view: Salary Setup and Basic pay.
        if not any(_has_perm(request.user, code) for code in ('employees.create', 'payroll.edit', 'payroll.view')):
            return error('You do not have permission to perform this action.', http_status=403)

        serializer = SalaryPreviewInputSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        data = serializer.validated_data

        employee = None
        if data.get('employee'):
            from apps.payroll.views.employee_salary import _resolve_employee
            employee = _resolve_employee(data['employee'])
            if employee is None:
                return error('Employee not found or is inactive.')

        structure = None
        if data.get('salary_structure'):
            structure = SalaryStructure.objects.filter(pk=data['salary_structure'], is_active=True).first()
            if structure is None:
                return error('That salary structure does not exist or is inactive.')

        try:
            preview = preview_full_month(
                monthly_ctc=data['monthly_ctc'], structure=structure, branch=_resolve_branch(data, employee),
                employee=employee, pf_mode=data['pf_mode'], esi_mode=data['esi_mode'],
                performance_hold=data['performance_hold'], employment_type=data.get('employment_type', ''),
            )
        except ValueError as exc:
            return error(str(exc))
        return success('Salary preview worked out.', preview)

"""PayrollSettings.statutory_on_earned_pay: PF, ESI and PT follow pay earned after loss-of-pay days (Sai Balaji's sheets)."""
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.payroll.engine.legacy import _compute_employee_payslip
from apps.payroll.models import BranchPayrollConfig, EmployeeSalaryConfig, SalaryComponent


def _basic_only():
    return [SalaryComponent(
        name='Basic', component_type=SalaryComponent.TYPE_EARNING, calculation_type=SalaryComponent.CALC_PCT_CTC,
        value=Decimal('100'), order=0, is_active=True,
    )]


def _branch():
    return SimpleNamespace(
        pf_applicable=True, pf_wage_ceiling=Decimal('25000'), pf_employee_rate=Decimal('12'), pf_employer_rate=Decimal('12'),
        pf_wage_basis=BranchPayrollConfig.PF_WAGE_BASIC_ONLY,
    )


def _statutory():
    def compute_pt(gross):
        return 0 if gross < 15000 else (150 if gross <= 20000 else 200)
    return SimpleNamespace(
        esi_applicable=True, esi_wage_ceiling=Decimal('21000'), esi_employee_rate=Decimal('0.75'),
        esi_employer_rate=Decimal('3.25'), esi_daily_wage_exemption_threshold=Decimal('176'), compute_pt=compute_pt,
        lwf_applicable=False, lwf_employee_amount=Decimal('0'), lwf_employer_amount=Decimal('0'), lwf_frequency='', lwf_due_months=[],
    )


def _run(monthly, lop_days, on_earned, days=31):
    config = SimpleNamespace(monthly_ctc=Decimal(monthly), annual_ctc=Decimal(monthly) * 12, pf_mode=EmployeeSalaryConfig.PF_MODE_CAPPED,
                             esi_mode=EmployeeSalaryConfig.ESI_MODE_STATE, earnings_override={}, effective_from=None)
    return _compute_employee_payslip(config, _basic_only(), _branch(), _statutory(), [], None, lop_days=Decimal(lop_days),
                                     total_working_days=days, cycle_month=10, statutory_on_earned_pay=on_earned)


class EarnedPayStatutoryTests(SimpleTestCase):
    def test_off_keeps_statutory_on_full_pay(self):
        result = _run('18600', '15.5', on_earned=False)
        self.assertEqual(result['pf_employee'], Decimal('2232'))     # 12% of 18,600
        self.assertEqual(result['pt_deduction'], Decimal('150'))

    def test_on_uses_earned_pay(self):
        result = _run('18600', '15.5', on_earned=True)               # half the 31 days lost: earned 9,300
        self.assertEqual(result['lop_deduction'], Decimal('9300'))
        self.assertEqual(result['pf_employee'], Decimal('1116'))     # 12% of 9,300
        self.assertEqual(result['pf_employer'], Decimal('1116'))
        self.assertEqual(result['esi_employer'], Decimal('302.25'))  # 3.25% of 9,300
        self.assertEqual(result['pt_deduction'], Decimal('0'))       # earned pay under 15,000

    def test_esi_cover_still_decided_on_full_monthly_pay(self):
        # 40,000 a month is above the ESI ceiling even when LOP brings earned pay under it.
        self.assertEqual(_run('40000', '20', on_earned=True)['esi_employer'], Decimal('0'))

    def test_pf_ceiling_applies_after_earning(self):
        result = _run('62000', '15.5', on_earned=True)               # earned basic 31,000 -> capped at 25,000
        self.assertEqual(result['pf_employer'], Decimal('3000'))

    def test_income_tax_can_be_switched_off(self):
        config = SimpleNamespace(monthly_ctc=Decimal('300000'), annual_ctc=Decimal('3600000'), pf_mode=EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE,
                                 esi_mode=EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE, earnings_override={}, effective_from=None)
        with_tax = _compute_employee_payslip(config, _basic_only(), _branch(), None, [], None, total_working_days=31, cycle_month=10)
        without = _compute_employee_payslip(config, _basic_only(), _branch(), None, [], None, total_working_days=31, cycle_month=10,
                                            deduct_income_tax=False)
        self.assertGreater(with_tax['income_tax'], 0)
        self.assertEqual(without['income_tax'], Decimal('0'))
        self.assertEqual(without['net_pay'], with_tax['net_pay'] + with_tax['income_tax'])

    def test_branch_without_pf_settings_uses_the_settings_defaults(self):
        config = SimpleNamespace(monthly_ctc=Decimal('40000'), annual_ctc=Decimal('480000'), pf_mode=EmployeeSalaryConfig.PF_MODE_BRANCH,
                                 esi_mode=EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE, earnings_override={}, effective_from=None)
        result = _compute_employee_payslip(config, _basic_only(), None, None, [], None, total_working_days=31, cycle_month=10,
                                           pf_fallback=(Decimal('12'), Decimal('25000')))
        self.assertEqual(result['pf_employer'], Decimal('3000'))     # 12% of a 25,000 ceiling, not the old fixed 15,000

    def test_performance_hold_takes_a_share_of_earned_pay(self):
        config = SimpleNamespace(monthly_ctc=Decimal('31000'), annual_ctc=Decimal('372000'), pf_mode=EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE,
                                 esi_mode=EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE, earnings_override={}, effective_from=None)
        result = _compute_employee_payslip(config, _basic_only(), _branch(), None, [], None, lop_days=Decimal('1'), total_working_days=31,
                                           cycle_month=10, statutory_on_earned_pay=True, performance_hold_percent=Decimal('10'))
        self.assertEqual(result['other_deductions']['Performance pay held'], 3000.0)   # 10% of 30,000 earned
        self.assertEqual(result['net_pay'], Decimal('31000') - Decimal('1000') - Decimal('3000'))

    def test_rounding_settings(self):
        exact = _run('18600', '15.5', on_earned=True)
        self.assertEqual(exact['esi_employer'], Decimal('302.25'))
        config = SimpleNamespace(monthly_ctc=Decimal('18600'), annual_ctc=Decimal('223200'), pf_mode=EmployeeSalaryConfig.PF_MODE_CAPPED,
                                 esi_mode=EmployeeSalaryConfig.ESI_MODE_STATE, earnings_override={}, effective_from=None)
        rounded = _compute_employee_payslip(config, _basic_only(), _branch(), _statutory(), [], None, lop_days=Decimal('15.5'),
                                            total_working_days=31, cycle_month=10, statutory_on_earned_pay=True,
                                            contribution_rounding='up', net_pay_rounding='nearest')
        self.assertEqual(rounded['esi_employer'], Decimal('303'))
        self.assertEqual(rounded['esi_employee'], Decimal('70'))         # 69.75 rounded up
        self.assertEqual(rounded['net_pay'], rounded['net_pay'].to_integral_value())
        self.assertEqual(rounded['gross_earnings'] - rounded['total_deductions'], rounded['net_pay'])

    def test_no_negative_net_with_heavy_lop(self):
        self.assertGreaterEqual(_run('18600', '30', on_earned=True)['net_pay'], 0)

"""Salary structures that take employer contributions out of the CTC (Sai Balaji requirements 4.5 and 4.6).

The two worked examples are the requirements document's own (page 9): CTC 30,000 -> net 24,856; CTC 60,000 -> net 53,800."""
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.payroll.engine.legacy import _compute_employee_payslip
from apps.payroll.models import BranchPayrollConfig, EmployeeSalaryConfig, SalaryComponent


def _components():
    return [
        SalaryComponent(name='Basic', component_type=SalaryComponent.TYPE_EARNING, calculation_type=SalaryComponent.CALC_PCT_CTC,
                        value=Decimal('60'), order=0, is_active=True),
        SalaryComponent(name='Other Allowances', component_type=SalaryComponent.TYPE_ALLOWANCE,
                        calculation_type=SalaryComponent.CALC_BALANCE_CTC, value=Decimal('0'), order=1, is_active=True),
    ]


def _branch():
    return SimpleNamespace(pf_applicable=True, pf_wage_ceiling=Decimal('25000'), pf_employee_rate=Decimal('12'),
                           pf_employer_rate=Decimal('12'), pf_wage_basis=BranchPayrollConfig.PF_WAGE_BASIC_ONLY)


def _telangana():
    def compute_pt(gross):
        return 0 if gross <= 15000 else (150 if gross <= 20000 else 200)
    return SimpleNamespace(esi_applicable=True, esi_wage_ceiling=Decimal('21000'), esi_employee_rate=Decimal('0.75'),
                           esi_employer_rate=Decimal('3.25'), esi_daily_wage_exemption_threshold=Decimal('176'), compute_pt=compute_pt,
                           lwf_applicable=False, lwf_employee_amount=Decimal('0'), lwf_employer_amount=Decimal('0'),
                           lwf_frequency='', lwf_due_months=[])


def _run(ctc, lop_days='0', days=26, employer_esi_in_ctc=False):
    config = SimpleNamespace(monthly_ctc=Decimal(ctc), annual_ctc=Decimal(ctc) * 12, pf_mode=EmployeeSalaryConfig.PF_MODE_BRANCH,
                             esi_mode=EmployeeSalaryConfig.ESI_MODE_STATE, earnings_override={}, effective_from=None)
    structure = SimpleNamespace(ctc_includes_employer_pf=True, employer_esi_in_ctc=employer_esi_in_ctc)
    return _compute_employee_payslip(config, _components(), _branch(), _telangana(), [], structure, lop_days=Decimal(lop_days),
                                     total_working_days=days, cycle_month=10, statutory_on_earned_pay=True)


class CtcFirstStructureTests(SimpleTestCase):
    def test_requirements_example_ctc_30000(self):
        result = _run('30000')
        self.assertEqual(result['pf_employer'], Decimal('3000'))
        self.assertEqual(result['gross_earnings'], Decimal('27000'))
        self.assertEqual(result['basic'], Decimal('16200'))
        self.assertEqual(result['pf_employee'], Decimal('1944'))
        self.assertEqual(result['pt_deduction'], Decimal('200'))
        self.assertEqual((result['esi_employee'], result['income_tax']), (Decimal('0'), Decimal('0')))
        self.assertEqual(result['net_pay'], Decimal('24856'))

    def test_requirements_example_ctc_60000(self):
        result = _run('60000')
        self.assertEqual(result['gross_earnings'], Decimal('57000'))
        self.assertEqual(result['basic'], Decimal('34200'))
        self.assertEqual(result['pf_employee'], Decimal('3000'))        # 12% of the 25,000 ceiling
        self.assertEqual(result['net_pay'], Decimal('53800'))

    def test_loss_of_pay_is_on_ctc(self):
        # Requirements 4.5: CTC 25,000 over 26 working days is 961.54 a day.
        result = _run('25000', lop_days='1')
        self.assertEqual(result['lop_deduction'].quantize(Decimal('0.01')), Decimal('961.54'))
        half = _run('25000', lop_days='0.5', days=25)
        self.assertEqual(half['lop_deduction'].quantize(Decimal('0.01')), Decimal('500.00'))

    def test_employer_esi_taken_out_of_ctc(self):
        on_top = _run('20000')
        inside = _run('20000', employer_esi_in_ctc=True)
        self.assertEqual(on_top['gross_earnings'], Decimal('17600'))   # 20,000 less 12% employer PF
        # Gross plus employer ESI now adds back up to 17,600.
        self.assertAlmostEqual(float(inside['gross_earnings'] + inside['esi_employer']), 17600.0, places=2)
        self.assertGreater(inside['esi_employee'], 0)

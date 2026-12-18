"""Monthly-CTC-first salary structures, following the client's salary sheet (owner's rules, 17 Dec 2026):

    CTC = Fixed Gross + employer PF + employer ESI (ESI only while Fixed Gross <= 21,000)
      Head Office (Basic 60%):     Gross = ROUND(CTC / 1.1045) with ESI, ROUND(CTC / 1.072) without, CTC - 3,000 once capped
      Non-Technical (Basic 85%):   1.1345 / 1.102 / CTC - 3,000
    Fixed components: ROUND(Gross x %), Head Office 60/20/10/10, Non-Technical 85/5/5/5
    Earned component = ROUND(fixed x paid days / days);  earned Gross = their sum
    EPS wage = MIN(earned Basic, 25,000);  PF = ROUND(EPS wage x 12%) (employee on full earned Basic only with VPF)
    ESI = ROUNDUP(earned Gross x 3.25% / 0.75%);  PT on earned Gross

The first five tests are the sample rows the owner gave (31 of 31 days paid)."""
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.payroll.engine.legacy import _compute_employee_payslip
from apps.payroll.models import BranchPayrollConfig, EmployeeSalaryConfig, SalaryComponent

HEAD_OFFICE = (('Basic', '60'), ('HRA', '20'), ('Allowances', '10'), ('Other Allowances', '10'))
NON_TECHNICAL = (('Basic', '85'), ('HRA', '5'), ('Allowances', '5'), ('Other Allowances', '5'))


def _components(split):
    return [SalaryComponent(name=name, component_type=SalaryComponent.TYPE_EARNING if name == 'Basic' else SalaryComponent.TYPE_ALLOWANCE,
                            calculation_type=SalaryComponent.CALC_PCT_CTC, value=Decimal(pct), order=order, is_active=True)
            for order, (name, pct) in enumerate(split)]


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


def _run(ctc, split=HEAD_OFFICE, lop_days='0', days=31, pf_mode=EmployeeSalaryConfig.PF_MODE_CAPPED,
         esi_mode=EmployeeSalaryConfig.ESI_MODE_STATE):
    config = SimpleNamespace(monthly_ctc=Decimal(ctc), annual_ctc=Decimal(ctc) * 12, pf_mode=pf_mode, esi_mode=esi_mode,
                             earnings_override={}, effective_from=None)
    structure = SimpleNamespace(ctc_includes_employer_pf=True, employer_esi_in_ctc=True)
    return _compute_employee_payslip(config, _components(split), _branch(), _telangana(), [], structure, lop_days=Decimal(lop_days),
                                     total_working_days=days, cycle_month=12, statutory_on_earned_pay=True)


class OwnerSampleRowTests(SimpleTestCase):
    def assertRow(self, result, gross, basic, eps_wage, er_pf, er_esi, ee_pf, ee_esi, pt):
        self.assertEqual(result['gross_earnings'], Decimal(gross))
        self.assertEqual(result['basic'], Decimal(basic))
        self.assertEqual(result['pf_wage_base'], Decimal(eps_wage))
        self.assertEqual((result['pf_employer'], result['esi_employer']), (Decimal(er_pf), Decimal(er_esi)))
        self.assertEqual((result['pf_employee'], result['esi_employee']), (Decimal(ee_pf), Decimal(ee_esi)))
        self.assertEqual(result['pt_deduction'], Decimal(pt))

    def test_1_head_office_ctc_15000(self):
        self.assertRow(_run('15000'), 13581, 8149, 8149, 978, 442, 978, 102, 0)

    def test_2_head_office_ctc_23000(self):
        # The sheet's Fixed Gross cell is ROUND(23,000 / 1.1045) = 20,824, but its components round one by one to
        # 12,494 + 4,165 + 2,082 + 2,082 = 20,823, which is what it pays for a full month. The payslip holds the 20,823.
        self.assertRow(_run('23000'), 20823, 12494, 12494, 1499, 677, 1499, 157, 200)

    def test_3_head_office_ctc_88000(self):
        self.assertRow(_run('88000'), 85000, 51000, 25000, 3000, 0, 3000, 0, 200)

    def test_4_head_office_ctc_88000_with_vpf(self):
        result = _run('88000', pf_mode=EmployeeSalaryConfig.PF_MODE_EMPLOYEE_ACTUAL)
        self.assertRow(result, 85000, 51000, 25000, 3000, 0, 6120, 0, 200)

    def test_5_non_technical_gross_18823(self):
        result = _run('21355', split=NON_TECHNICAL)     # 18,823 x 1.1345, rounded
        self.assertRow(result, 18823, 16000, 16000, 1920, 612, 1920, 142, 150)
        self.assertEqual((result['hra'], result['other_earnings']['Allowances'], result['other_earnings']['Other Allowances']),
                         (Decimal('941'), 941.0, 941.0))


class SheetRuleTests(SimpleTestCase):
    def test_full_month_ctc_is_gross_plus_employer_pf_and_esi(self):
        result = _run('15000')
        self.assertEqual(result['gross_earnings'] + result['pf_employer'] + result['esi_employer'], Decimal('15001'))  # sheet rounding

    def test_loss_of_pay_rounds_each_component(self):
        # 13,581 Gross, 2 of 31 days lost: Basic 8,149 -> 7,623; HRA 2,716 -> 2,541; 1,358 -> 1,270 twice.
        result = _run('15000', lop_days='2')
        self.assertEqual(result['lop_deduction'], Decimal('13581') - Decimal('12704'))
        self.assertEqual(result['pf_wage_base'], Decimal('7623'))
        self.assertEqual(result['pf_employee'], Decimal('915'))
        self.assertEqual(result['esi_employee'], Decimal('96'))      # ROUNDUP(12,704 x 0.75%)
        self.assertEqual(result['esi_employer'], Decimal('413'))     # ROUNDUP(12,704 x 3.25%)
        self.assertEqual(result['net_pay'], Decimal('12704') - 915 - 96)

    def test_esi_boundary_switches_to_pf_only_divisor(self):
        self.assertEqual(_run('23194')['gross_earnings'], Decimal('21000'))   # still ESI-covered
        self.assertEqual(_run('23300')['gross_earnings'], Decimal('21736'))   # ROUND(23,300 / 1.072) = 21,735; parts sum to 21,736
        self.assertEqual(_run('23300')['esi_employer'], Decimal('0'))

    def test_no_pf_no_esi_category_pays_pt_only(self):
        result = _run('25000', pf_mode=EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE, esi_mode=EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE)
        self.assertEqual(result['gross_earnings'], Decimal('25000'))
        self.assertEqual((result['pf_employee'], result['pf_employer'], result['esi_employee']), (Decimal('0'), Decimal('0'), Decimal('0')))
        self.assertEqual(result['net_pay'], Decimal('24800'))

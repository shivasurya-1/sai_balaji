"""Per-employee PF mode on EmployeeSalaryConfig: follow branch, capped, employee share on actual wage, or no PF."""
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.payroll.engine.legacy import _compute_employee_payslip
from apps.payroll.models import BranchPayrollConfig, EmployeeSalaryConfig, SalaryComponent

CEILING = Decimal('25000')


def _basic_only():
    # An unsaved component: the engine only reads its fields.
    return [SalaryComponent(
        name='Basic', component_type=SalaryComponent.TYPE_EARNING, calculation_type=SalaryComponent.CALC_PCT_CTC,
        value=Decimal('100'), order=0, is_active=True,
    )]


def _branch(pf_applicable=True):
    return SimpleNamespace(
        pf_applicable=pf_applicable, pf_wage_ceiling=CEILING, pf_employee_rate=Decimal('12'), pf_employer_rate=Decimal('12'),
        pf_wage_basis=BranchPayrollConfig.PF_WAGE_BASIC_ONLY,
    )


def _run(monthly_basic, pf_mode, branch=None):
    config = SimpleNamespace(
        monthly_ctc=Decimal(monthly_basic), annual_ctc=Decimal(monthly_basic) * 12, pf_mode=pf_mode,
        earnings_override={}, effective_from=None,
    )
    return _compute_employee_payslip(config, _basic_only(), branch or _branch(), None, [], None, total_working_days=26, cycle_month=10)


class PfModeTests(SimpleTestCase):
    def test_branch_mode_keeps_the_old_capped_behaviour(self):
        result = _run('40000', EmployeeSalaryConfig.PF_MODE_BRANCH)
        self.assertEqual(result['pf_employee'], Decimal('3000'))
        self.assertEqual(result['pf_employer'], Decimal('3000'))

    def test_capped(self):
        result = _run('40000', EmployeeSalaryConfig.PF_MODE_CAPPED)
        self.assertEqual((result['pf_employee'], result['pf_employer']), (Decimal('3000'), Decimal('3000')))

    def test_employee_share_on_actual_wage_employer_stays_capped(self):
        result = _run('40000', EmployeeSalaryConfig.PF_MODE_EMPLOYEE_ACTUAL)
        self.assertEqual(result['pf_employee'], Decimal('4800'))   # 12% of 40,000
        self.assertEqual(result['pf_employer'], Decimal('3000'))   # 12% of the 25,000 ceiling

    def test_not_applicable_means_no_pf_even_if_the_branch_has_pf(self):
        result = _run('40000', EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE)
        self.assertEqual((result['pf_employee'], result['pf_employer']), (Decimal('0'), Decimal('0')))

    def test_an_explicit_mode_applies_pf_even_when_the_branch_has_none(self):
        result = _run('20000', EmployeeSalaryConfig.PF_MODE_CAPPED, branch=_branch(pf_applicable=False))
        self.assertEqual(result['pf_employee'], Decimal('2400'))

    def test_below_the_ceiling_actual_and_capped_agree(self):
        capped = _run('16200', EmployeeSalaryConfig.PF_MODE_CAPPED)
        actual = _run('16200', EmployeeSalaryConfig.PF_MODE_EMPLOYEE_ACTUAL)
        self.assertEqual(capped['pf_employee'], actual['pf_employee'])
        self.assertEqual(capped['pf_employee'], Decimal('1944'))   # the PDF's own worked example


class EsiModeTests(SimpleTestCase):
    def _run(self, esi_mode):
        statutory = SimpleNamespace(
            esi_applicable=True, esi_wage_ceiling=Decimal('21000'), esi_employee_rate=Decimal('0.75'),
            esi_employer_rate=Decimal('3.25'), esi_daily_wage_exemption_threshold=Decimal('176'),
            compute_pt=lambda gross: 0, lwf_applicable=False, lwf_employee_amount=Decimal('0'),
            lwf_employer_amount=Decimal('0'), lwf_frequency='', lwf_due_months=[],
        )
        config = SimpleNamespace(monthly_ctc=Decimal('18000'), annual_ctc=Decimal('216000'), esi_mode=esi_mode,
                                 pf_mode=EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE, earnings_override={}, effective_from=None)
        return _compute_employee_payslip(config, _basic_only(), _branch(), statutory, [], None, total_working_days=26, cycle_month=10)

    def test_state_mode_charges_esi_under_the_ceiling(self):
        self.assertGreater(self._run(EmployeeSalaryConfig.ESI_MODE_STATE)['esi_employee'], 0)

    def test_not_applicable_charges_no_esi(self):
        result = self._run(EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE)
        self.assertEqual((result['esi_employee'], result['esi_employer']), (Decimal('0'), Decimal('0')))

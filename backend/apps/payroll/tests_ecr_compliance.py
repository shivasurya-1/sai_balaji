"""Phase 1 tests: configurable PF/EPS/ESI ceilings, PF both_actual mode, ECR compliance, ESIC portal, and LOP edit."""
import datetime
import io
from decimal import Decimal
from types import SimpleNamespace

import openpyxl
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import EmployeeProfile
from apps.payroll.engine.legacy import _compute_employee_payslip
from apps.payroll.models import (
    BranchPayrollConfig,
    EmployeePayslip,
    EmployeeSalaryConfig,
    PayrollCycle,
    PayrollSettings,
    SalaryComponent,
    SalaryStructure,
)
from apps.payroll.views.ecr import (
    CycleECRValidateView,
    _build_ecr_pdf,
    _build_ecr_xlsx,
    _compute_ecr_rows,
    compute_ecr_challan_summary,
)
from apps.payroll.views.esic import CycleESICPortalDownloadView
from apps.payroll.views.payslips import UpdatePayslipReimbBonusView


def _basic_only():
    return [SalaryComponent(
        name='Basic', component_type=SalaryComponent.TYPE_EARNING,
        calculation_type=SalaryComponent.CALC_PCT_CTC, value=Decimal('100'), order=0, is_active=True,
    )]


def _branch(ceiling=Decimal('25000')):
    return SimpleNamespace(
        pf_applicable=True, pf_wage_ceiling=ceiling,
        pf_employee_rate=Decimal('12'), pf_employer_rate=Decimal('12'),
        pf_wage_basis=BranchPayrollConfig.PF_WAGE_BASIC_ONLY,
    )


def _statutory(ceiling='21000', pwd_ceiling=None):
    return SimpleNamespace(
        esi_applicable=True,
        esi_wage_ceiling=Decimal(ceiling),
        esi_pwd_wage_ceiling=Decimal(pwd_ceiling) if pwd_ceiling is not None else None,
        esi_employee_rate=Decimal('0.75'),
        esi_employer_rate=Decimal('3.25'),
        esi_daily_wage_exemption_threshold=Decimal('176'),
        compute_pt=lambda gross: 0,
        lwf_applicable=False, lwf_employee_amount=Decimal('0'),
        lwf_employer_amount=Decimal('0'), lwf_frequency='', lwf_due_months=[],
    )


class ConfigurableCeilingsUnitTests(SimpleTestCase):
    """Pure calculation tests verifying zero regression on existing modes + new both_actual & PwD ESI ceiling."""

    def test_both_actual_uncaps_employee_and_employer_pf(self):
        cfg = SimpleNamespace(
            monthly_ctc=Decimal('40000'), annual_ctc=Decimal('480000'),
            pf_mode=EmployeeSalaryConfig.PF_MODE_BOTH_ACTUAL,
            esi_mode=EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE,
            earnings_override={}, effective_from=None,
        )
        res = _compute_employee_payslip(cfg, _basic_only(), _branch(), None, [], None, total_working_days=26, cycle_month=10)
        self.assertEqual(res['pf_employee'], Decimal('4800'))
        self.assertEqual(res['pf_employer'], Decimal('4800'))

    def test_both_actual_with_ctc_first_structure(self):
        cfg = SimpleNamespace(
            monthly_ctc=Decimal('40000'), annual_ctc=Decimal('480000'),
            pf_mode=EmployeeSalaryConfig.PF_MODE_BOTH_ACTUAL,
            esi_mode=EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE,
            earnings_override={}, effective_from=None,
        )
        struct = SimpleNamespace(ctc_includes_employer_pf=True)
        res = _compute_employee_payslip(
            cfg, _basic_only(), _branch(), None, [], struct,
            total_working_days=26, cycle_month=10,
        )
        # Basic is all of Gross and both shares are uncapped: Gross = ROUND(40,000 / 1.12) = 35,714 (the salary sheet rounds
        # Gross to the rupee), and each PF share is ROUND(12% of it) = 4,286.
        self.assertEqual(res['gross_earnings'], Decimal('35714'))
        self.assertEqual(res['pf_employer'], Decimal('4286'))
        self.assertEqual(res['pf_employee'], Decimal('4286'))

    def test_pwd_esi_ceiling_applies_only_when_is_disabled(self):
        stat = _statutory(ceiling='21000', pwd_ceiling='25000')
        cfg = SimpleNamespace(
            monthly_ctc=Decimal('23000'), annual_ctc=Decimal('276000'),
            pf_mode=EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE,
            esi_mode=EmployeeSalaryConfig.ESI_MODE_STATE,
            earnings_override={}, effective_from=None,
        )
        regular = _compute_employee_payslip(cfg, _basic_only(), _branch(), stat, [], None, total_working_days=26, cycle_month=10, is_disabled=False)
        pwd = _compute_employee_payslip(cfg, _basic_only(), _branch(), stat, [], None, total_working_days=26, cycle_month=10, is_disabled=True)
        self.assertEqual((regular['esi_employee'], regular['esi_employer']), (Decimal('0'), Decimal('0')))
        self.assertGreater(pwd['esi_employee'], 0)
        self.assertGreater(pwd['esi_employer'], 0)

    def test_challan_summary_enforces_configurable_min_admin(self):
        rows = [
            {
                'epf_wages': 15000, 'edli_wages': 15000,
                'epf_contribution': 1800, 'eps_contribution': 1250, 'epf_eps_difference': 550,
            },
        ]
        settings_obj = PayrollSettings(epf_admin_rate=Decimal('0.50'), edli_rate=Decimal('0.50'), epf_admin_min_amount=Decimal('500'))
        summary = compute_ecr_challan_summary(rows, settings_obj)
        self.assertEqual(summary['account_1_total'], 2350)
        self.assertEqual(summary['account_2_admin'], 500)   # 0.5% of 15,000 = 75 -> floored to 500
        self.assertEqual(summary['account_10_eps'], 1250)
        self.assertEqual(summary['account_21_edli'], 75)
        self.assertEqual(summary['grand_total'], 4175)


class EcrEsicAndLopComplianceTests(TestCase):
    """DB-backed compliance checks for ECR diff bug fix, EPS cap/age, preflight validation, ESIC portal, and LOP edit."""

    @classmethod
    def setUpTestData(cls):
        cls.admin_role = make_role('p1_admin', permissions=['payroll.view', 'payroll.edit', 'settings.edit'])
        cls.admin = make_user('p1.admin@example.com', role=cls.admin_role, is_superuser=True)
        cls.emp_role = make_role('p1_emp')
        PayrollSettings.objects.update_or_create(
            defaults={
                'pf_default_wage_ceiling': Decimal('25000'),
                'eps_wage_ceiling': None,
                'eps_age_limit': 58,
                'epf_admin_min_amount': Decimal('500'),
                'statutory_on_earned_pay': True,
                'contribution_rounding': PayrollSettings.ROUNDING_NEAREST,
            }
        )

    def _make_cycle(self, status='payslips_generated'):
        return PayrollCycle.objects.create(
            cycle_start=datetime.date(2026, 9, 25),
            cycle_end=datetime.date(2026, 10, 24),
            pay_date=datetime.date(2026, 10, 31),
            status=status,
            created_by=self.admin,
        )

    def _make_emp(self, email, uan='101234567890', aadhar='Aadhar Name', dob=None, esi='3112345678'):
        user = make_user(email, role=self.emp_role, full_name='Test Employee')
        EmployeeProfile.objects.create(
            user=user, uan_number=uan, name_as_per_aadhar=aadhar,
            date_of_birth=dob, esi_number=esi,
        )
        return user

    def test_ecr_epf_eps_diff_uses_employer_pf_not_employee_pf(self):
        """Sai Balaji 30k CTC worked example: employer PF 3,000 vs employee PF 1,944."""
        cycle = self._make_cycle()
        emp = self._make_emp('p1.sb@example.com')
        EmployeePayslip.objects.create(
            cycle=cycle, employee=emp,
            annual_ctc=Decimal('360000'), monthly_ctc=Decimal('30000'),
            basic=Decimal('16200'), hra=Decimal('8100'), special_allowance=Decimal('2700'),
            gross_earnings=Decimal('27000'), total_working_days=26, lop_days=Decimal('0'),
            pf_wage_base=Decimal('16200'), pf_employee=Decimal('1944'), pf_employer=Decimal('3000'),
        )
        settings_obj = PayrollSettings.objects.first()
        rows = _compute_ecr_rows(cycle, settings_obj)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        # EPS = round(16200 * 8.33%) = 1349; EPF-EPS diff = 3000 - 1349 = 1651 (NOT 1944 - 1349 = 595).
        self.assertEqual(row['eps_contribution'], 1349)
        self.assertEqual(row['epf_eps_difference'], 1651)
        self.assertEqual(row['eps_contribution'] + row['epf_eps_difference'], 3000)

        challan = compute_ecr_challan_summary(rows, settings_obj)
        self.assertTrue(_build_ecr_xlsx(cycle, rows, challan=challan).startswith(b'PK'))
        self.assertTrue(_build_ecr_pdf(cycle, rows, challan=challan).startswith(b'%PDF'))

    def test_ecr_respects_eps_ceiling_age_limit_and_pf_exempt(self):
        cycle = self._make_cycle()
        senior = self._make_emp('p1.senior@example.com', uan='101234567891', dob=datetime.date(1965, 1, 1))
        capped = self._make_emp('p1.capped@example.com', uan='101234567892', dob=datetime.date(1995, 5, 1))
        exempt = self._make_emp('p1.exempt@example.com', uan='', dob=datetime.date(1995, 5, 1))

        EmployeePayslip.objects.create(
            cycle=cycle, employee=senior, annual_ctc=Decimal('480000'), monthly_ctc=Decimal('40000'),
            basic=Decimal('25000'), gross_earnings=Decimal('40000'), total_working_days=26,
            pf_wage_base=Decimal('25000'), pf_employee=Decimal('3000'), pf_employer=Decimal('3000'),
        )
        EmployeePayslip.objects.create(
            cycle=cycle, employee=capped, annual_ctc=Decimal('480000'), monthly_ctc=Decimal('40000'),
            basic=Decimal('25000'), gross_earnings=Decimal('40000'), total_working_days=26,
            pf_wage_base=Decimal('25000'), pf_employee=Decimal('3000'), pf_employer=Decimal('3000'),
        )
        EmployeePayslip.objects.create(
            cycle=cycle, employee=exempt, annual_ctc=Decimal('480000'), monthly_ctc=Decimal('40000'),
            basic=Decimal('25000'), gross_earnings=Decimal('40000'), total_working_days=26,
            pf_wage_base=Decimal('0'), pf_employee=Decimal('0'), pf_employer=Decimal('0'),
        )

        settings_obj = PayrollSettings.objects.first()
        settings_obj.eps_wage_ceiling = Decimal('15000')
        settings_obj.save(update_fields=['eps_wage_ceiling'])

        rows = {r['uan']: r for r in _compute_ecr_rows(cycle, settings_obj)}
        # Age >= 58: zero EPS, entire 3,000 employer share to EPF-EPS diff.
        self.assertEqual(rows['101234567891']['pension_wages'], 0)
        self.assertEqual(rows['101234567891']['eps_contribution'], 0)
        self.assertEqual(rows['101234567891']['epf_eps_difference'], 3000)
        # Custom EPS ceiling 15,000: EPS = 1,250, EPF-EPS diff = 1,750.
        self.assertEqual(rows['101234567892']['pension_wages'], 15000)
        self.assertEqual(rows['101234567892']['eps_contribution'], 1250)
        self.assertEqual(rows['101234567892']['epf_eps_difference'], 1750)
        # PF-exempt employee: all PF/EPS/EDLI wages are 0.
        self.assertEqual(rows['']['epf_wages'], 0)
        self.assertEqual(rows['']['edli_wages'], 0)

    def test_ecr_validate_flags_bad_uan_and_esic_portal_has_6_columns(self):
        cycle = self._make_cycle()
        bad = self._make_emp('p1.baduan@example.com', uan='12345', aadhar='', esi='3112345678')
        EmployeePayslip.objects.create(
            cycle=cycle, employee=bad, annual_ctc=Decimal('216000'), monthly_ctc=Decimal('18000'),
            basic=Decimal('10800'), gross_earnings=Decimal('18000'), total_working_days=26, lop_days=Decimal('2'),
            pf_wage_base=Decimal('10800'), pf_employee=Decimal('1296'), pf_employer=Decimal('1296'),
            esi_employee=Decimal('135'), esi_employer=Decimal('585'),
        )

        factory = APIRequestFactory()
        req = factory.get(f'/api/payroll/cycles/{cycle.pk}/ecr/validate/')
        force_authenticate(req, user=self.admin)
        resp = CycleECRValidateView.as_view()(req, cycle_pk=cycle.pk)
        self.assertEqual(resp.status_code, 200)
        data = resp.data['data']
        self.assertFalse(data['ready_to_file'])
        self.assertEqual(len(data['blocking_issues']), 1)
        self.assertEqual(len(data['warnings']), 1)
        self.assertIn('grand_total', data['challan_summary'])

        req_esic = factory.get(f'/api/payroll/cycles/{cycle.pk}/esic/portal/')
        force_authenticate(req_esic, user=self.admin)
        resp_esic = CycleESICPortalDownloadView.as_view()(req_esic, cycle_pk=cycle.pk)
        self.assertEqual(resp_esic.status_code, 200)
        wb = openpyxl.load_workbook(io.BytesIO(resp_esic.content))
        ws = wb.active
        headers = [ws.cell(1, c).value for c in range(1, 7)]
        self.assertEqual(headers[0], 'IP Number (10 Digits)')
        self.assertEqual(ws.cell(2, 1).value, '3112345678')
        self.assertEqual(ws.cell(2, 3).value, 24)  # 26 working - 2 LOP = 24 paid days

    def test_manual_lop_edit_on_ctc_first_payslip_recomputes_correctly(self):
        cycle = self._make_cycle(status='payslips_generated')
        emp = self._make_emp('p1.lop@example.com')
        struct = SalaryStructure.objects.create(name='P1 CTC First', ctc_includes_employer_pf=True)
        ps = EmployeePayslip.objects.create(
            cycle=cycle, employee=emp, salary_structure=struct,
            annual_ctc=Decimal('360000'), monthly_ctc=Decimal('30000'),
            basic=Decimal('16200'), hra=Decimal('8100'), special_allowance=Decimal('2700'),
            gross_earnings=Decimal('27000'), total_working_days=30, lop_days=Decimal('0'),
            lop_deduction=Decimal('0'), pf_wage_base=Decimal('16200'),
            pf_employee=Decimal('1944'), pf_employer=Decimal('3000'),
            other_deductions={'Loan / Advance Recovery': 1000.0},
            total_deductions=Decimal('2944'), net_pay=Decimal('24056'),
        )

        factory = APIRequestFactory()
        req = factory.patch(f'/api/payroll/payslips/{ps.pk}/reimb-bonus/', {'lop_days': '3'}, format='json')
        force_authenticate(req, user=self.admin)
        resp = UpdatePayslipReimbBonusView.as_view()(req, pk=ps.pk)
        self.assertEqual(resp.status_code, 200)
        ps.refresh_from_db()
        # LOP = 3/30 * 27,000 Gross = 2,700 (each component is earned as fixed / days x paid days).
        self.assertEqual(ps.lop_deduction, Decimal('2700.00'))
        # Earned ratio = 0.9 -> both PF shares = 12% of earned Basic (16200 * 0.9 = 14,580) = 1750 (nearest).
        self.assertEqual(ps.pf_employee, Decimal('1750.00'))
        self.assertEqual(ps.pf_employer, Decimal('1750.00'))
        # Total deductions MUST still include the 1,000 Loan Recovery!
        self.assertEqual(ps.total_deductions, Decimal('5450.00'))
        self.assertEqual(ps.net_pay, Decimal('21550.00'))

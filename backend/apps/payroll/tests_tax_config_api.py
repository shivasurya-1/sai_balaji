"""Phase 3 tests: editable Income Tax (TDS) settings, FY cloning, surcharge, live rent HRA, and parity."""
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.factories import make_role, make_user
from apps.payroll.engine.legacy import _compute_employee_payslip
from apps.payroll.models import BranchPayrollConfig, EmployeeSalaryConfig, SalaryComponent
from apps.payroll.models_tax_year import TaxSection, TaxYearConfig
from apps.payroll.services_income_tax import estimate_annual_tax, estimate_monthly_tds
from apps.payroll.views.tax_config import (
    TaxConfigCopyYearView,
    TaxConfigDetailView,
    TaxConfigListView,
    TaxConfigPreviewView,
    TaxSectionDetailView,
)


class IncomeTaxEngineEnhancementTests(SimpleTestCase):
    """Pure calculation tests for configurable tax_config, surcharge marginal relief, and live HRA rent exemption."""

    def test_custom_tax_config_overrides_hardcoded_slabs(self):
        custom = SimpleNamespace(
            slabs=[
                {'start': '0', 'end': '500000', 'rate': '0.00'},
                {'start': '500000', 'end': None, 'rate': '0.10'},
            ],
            rebate_threshold=Decimal('500000'),
            standard_deduction=Decimal('100000'),
            cess_rate=Decimal('0.04'),
            surcharge_slabs=[],
        )
        # 10,00,000 - 1,00,000 std = 9,00,000 taxable -> 10% on (9L - 5L) = 40,000 + 4% cess = 41,600.
        self.assertEqual(estimate_annual_tax(Decimal('1000000'), 'new', tax_config=custom), Decimal('41600.00'))

    def test_surcharge_with_marginal_relief(self):
        cfg = SimpleNamespace(
            slabs=[{'start': '0', 'end': None, 'rate': '0.30'}],
            rebate_threshold=Decimal('0'),
            standard_deduction=Decimal('0'),
            cess_rate=Decimal('0.00'),
            surcharge_slabs=[{'min': '5000000', 'max': '10000000', 'rate': '0.10'}],
        )
        # At 60L: tax = 18L, surcharge = 1.8L (<= 10L excess) -> 19.8L.
        self.assertEqual(estimate_annual_tax(Decimal('6000000'), 'new', tax_config=cfg), Decimal('1980000.00'))
        # At 50,10,000: base tax = 15,03,000, raw surcharge = 1,50,300 > 10,000 excess -> capped at +10,000 = 15,13,000.
        self.assertEqual(estimate_annual_tax(Decimal('5010000'), 'new', tax_config=cfg), Decimal('1513000.00'))

    def test_live_payslip_uses_declared_rent_hra_under_old_regime(self):
        comps = [
            SalaryComponent(name='Basic', component_type=SalaryComponent.TYPE_EARNING, calculation_type=SalaryComponent.CALC_PCT_CTC, value=Decimal('50'), order=0, is_active=True),
            SalaryComponent(name='HRA', component_type=SalaryComponent.TYPE_EARNING, calculation_type=SalaryComponent.CALC_PCT_BASIC, value=Decimal('50'), order=1, is_active=True),
            SalaryComponent(name='Special Allowance', component_type=SalaryComponent.TYPE_EARNING, calculation_type=SalaryComponent.CALC_BALANCE_CTC, value=Decimal('0'), order=2, is_active=True),
        ]
        branch = SimpleNamespace(
            pf_applicable=False, pf_wage_ceiling=Decimal('25000'),
            pf_employee_rate=Decimal('12'), pf_employer_rate=Decimal('12'),
            pf_wage_basis=BranchPayrollConfig.PF_WAGE_BASIC_ONLY,
        )
        sal_cfg = SimpleNamespace(
            monthly_ctc=Decimal('100000'), annual_ctc=Decimal('1200000'),
            pf_mode=EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE,
            esi_mode=EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE,
            earnings_override={}, effective_from=None,
        )
        no_rent = _compute_employee_payslip(
            sal_cfg, comps, branch, None, [], None, total_working_days=26, cycle_month=10,
            tax_regime='old', declared_investments={},
        )
        with_rent = _compute_employee_payslip(
            sal_cfg, comps, branch, None, [], None, total_working_days=26, cycle_month=10,
            tax_regime='old',
            declared_investments={'_details': {'hra': {'monthly_rent': 25000, 'months': 12, 'metro': True}}},
        )
        self.assertLess(with_rent['income_tax'], no_rent['income_tax'])


class TaxConfigApiTests(TestCase):
    """DB-backed tests for tax-config GET/PUT, copy-year, section cap edit, and live preview."""

    @classmethod
    def setUpTestData(cls):
        cls.admin_role = make_role('p3_admin', permissions=['payroll.view', 'payroll.edit'])
        cls.admin = make_user('p3.admin@example.com', role=cls.admin_role, is_superuser=True)

    def test_list_auto_seeds_update_copy_year_and_preview(self):
        factory = APIRequestFactory()
        # 1. GET auto-seeds FY2026-27 when empty.
        req = factory.get('/api/payroll/tax-config/')
        force_authenticate(req, user=self.admin)
        resp = TaxConfigListView.as_view()(req)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(2026, resp.data['data']['financial_years'])
        configs = resp.data['data']['configs']
        new_cfg = next(c for c in configs if c['regime_code'] == 'new' and c['financial_year_start'] == 2026)

        # 2. Clone FY2026 -> FY2027.
        clone_req = factory.post(
            '/api/payroll/tax-config/copy-year/',
            {'source_financial_year_start': 2026, 'target_financial_year_start': 2027},
            format='json',
        )
        force_authenticate(clone_req, user=self.admin)
        clone_resp = TaxConfigCopyYearView.as_view()(clone_req)
        self.assertEqual(clone_resp.status_code, 201)
        fy27_new = next(c for c in clone_resp.data['data'] if c['regime_code'] == 'new')

        # 3. Update FY2027 standard deduction to 1,00,000.
        put_req = factory.put(
            f"/api/payroll/tax-config/{fy27_new['id']}/",
            {'standard_deduction': '100000.00', 'source_citation': 'Test Budget 2027'},
            format='json',
        )
        force_authenticate(put_req, user=self.admin)
        put_resp = TaxConfigDetailView.as_view()(put_req, pk=fy27_new['id'])
        self.assertEqual(put_resp.status_code, 200)

        # Live estimate_monthly_tds reads FY2027 row (different from FY2026).
        tds_2026 = estimate_monthly_tds(Decimal('150000'), 'new', financial_year_start=2026)
        tds_2027 = estimate_monthly_tds(Decimal('150000'), 'new', financial_year_start=2027)
        self.assertLess(tds_2027, tds_2026)

        # 4. Update TaxSection 80C cap.
        sec_80c = TaxSection.objects.get(code='80C')
        sec_req = factory.put(f'/api/payroll/tax-sections/{sec_80c.pk}/', {'cap_amount': '200000.00'}, format='json')
        force_authenticate(sec_req, user=self.admin)
        sec_resp = TaxSectionDetailView.as_view()(sec_req, pk=sec_80c.pk)
        self.assertEqual(sec_resp.status_code, 200)
        sec_80c.refresh_from_db()
        self.assertEqual(sec_80c.cap_amount, Decimal('200000.00'))

        # 5. Live preview endpoint returns monthly TDS & effective rate.
        prev_req = factory.post(
            '/api/payroll/tax-config/preview/',
            {'annual_gross': '1800000', 'regime': 'new', 'financial_year_start': 2026},
            format='json',
        )
        force_authenticate(prev_req, user=self.admin)
        prev_resp = TaxConfigPreviewView.as_view()(prev_req)
        self.assertEqual(prev_resp.status_code, 200)
        self.assertEqual(Decimal(prev_resp.data['data']['monthly_tds']), tds_2026)
        self.assertIsNotNone(TaxYearConfig.objects.get(pk=new_cfg['id']))

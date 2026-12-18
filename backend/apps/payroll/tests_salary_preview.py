"""POST /api/payroll/salary-preview/: one full month for a MONTHLY CTC, worked out by the real payroll engine with the
branch's PF settings and the state's ESI/PT rules — so the Basic pay dialog, the Hire wizard and Salary Setup show what
the payroll run pays. Also: Salary Setup saves accept a monthly CTC (stored x 12)."""
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.branch.models import Branch, City, State
from apps.payroll.models import (
    BranchPayrollConfig, EmployeeSalaryConfig, PayrollSettings, SalaryComponent, SalaryStructure, StatutoryConfig,
)

URL = reverse('salary-preview')
HEAD_OFFICE = (('Basic', '60'), ('HRA', '20'), ('Allowances', '10'), ('Other Allowances', '10'))


class SalaryPreviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        state, _ = State.objects.get_or_create(code='SPV', defaults={'name': 'Preview Test State'})
        city, _ = City.objects.get_or_create(name='Preview City', state=state)
        cls.branch = Branch.objects.create(branch_code='SPV01', branch_name='Preview Head Office', address='Synthetic',
                                           state=state, city=city)
        StatutoryConfig.objects.filter(state=state).delete()
        StatutoryConfig.objects.create(
            state=state, esi_applicable=True, esi_wage_ceiling=Decimal('21000'), esi_employee_rate=Decimal('0.75'),
            esi_employer_rate=Decimal('3.25'), esi_daily_wage_exemption_threshold=Decimal('176'), pt_applicable=True,
            pt_slabs=[{'min': 0, 'max': 15000, 'amount': 0}, {'min': 15001, 'max': 20000, 'amount': 150},
                      {'min': 20001, 'max': None, 'amount': 200}],
        )
        cls.structure = SalaryStructure.objects.create(name='Preview Head Office 60/20/10/10', ctc_includes_employer_pf=True,
                                                       employer_esi_in_ctc=True)
        for order, (name, pct) in enumerate(HEAD_OFFICE):
            SalaryComponent.objects.create(
                structure=cls.structure, name=name, order=order, value=Decimal(pct),
                component_type=SalaryComponent.TYPE_EARNING if name == 'Basic' else SalaryComponent.TYPE_ALLOWANCE,
                calculation_type=SalaryComponent.CALC_PCT_CTC,
            )
        BranchPayrollConfig.objects.create(branch=cls.branch, salary_structure=cls.structure, pf_applicable=True,
                                           pf_wage_ceiling=Decimal('25000'), pf_employee_rate=Decimal('12'),
                                           pf_employer_rate=Decimal('12'), pf_wage_basis=BranchPayrollConfig.PF_WAGE_BASIC_ONLY)
        settings = PayrollSettings.objects.first() or PayrollSettings.objects.create()
        settings.net_pay_rounding = PayrollSettings.ROUNDING_NONE
        settings.save()

    def setUp(self):
        cache.clear()
        self.admin = make_user('preview-admin@example.com', is_superuser=True)
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def _preview(self, **body):
        payload = {'salary_structure': str(self.structure.id), 'branch': self.branch.pk, 'pf_mode': 'capped', **body}
        return self.client.post(URL, payload, format='json')

    def test_head_office_ctc_15000_matches_the_salary_sheet(self):
        response = self._preview(monthly_ctc='15000')
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data['data']
        self.assertEqual((data['gross'], data['basic']), (13581, 8149))
        self.assertEqual((data['employer_pf'], data['employer_esi']), (978, 442))
        self.assertEqual((data['employee_pf'], data['employee_esi'], data['pt']), (978, 102, 0))
        self.assertEqual(data['net_pay'], 13581 - 978 - 102)
        self.assertEqual([row['name'] for row in data['components']], ['Basic', 'HRA', 'Allowances', 'Other Allowances'])
        self.assertEqual((data['monthly_ctc'], data['annual_ctc']), (15000, 180000))

    def test_structure_defaults_to_the_branch_structure(self):
        response = self.client.post(URL, {'monthly_ctc': '15000', 'branch_name': self.branch.branch_name}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data['data']['salary_structure'], response.data['data']['gross']), (str(self.structure.id), 13581))

    def test_no_pf_no_esi(self):
        data = self._preview(monthly_ctc='25000', pf_mode='not_applicable', esi_mode='not_applicable').data['data']
        self.assertEqual((data['gross'], data['employee_pf'], data['employer_pf'], data['employee_esi']), (25000, 0, 0, 0))
        self.assertEqual((data['pt'], data['net_pay']), (200, 24800))

    def test_pf_on_full_basic_uncaps_only_the_employee_share(self):
        data = self._preview(monthly_ctc='88000', pf_mode='employee_actual').data['data']
        self.assertEqual((data['gross'], data['employer_pf'], data['employee_pf']), (85000, 3000, 6120))

    def test_annual_ctc_is_still_accepted(self):
        self.assertEqual(self._preview(annual_ctc='180000').data['data']['gross'], 13581)

    def test_invalid_ctc_is_refused(self):
        for body in ({}, {'monthly_ctc': '0'}, {'monthly_ctc': '-5'}, {'monthly_ctc': 'abc'}):
            self.assertEqual(self._preview(**body).status_code, 400, body)

    def test_needs_a_payroll_or_hiring_right(self):
        client = APIClient()
        client.force_authenticate(make_user('preview-nobody@example.com', role=make_role('preview_nobody')))
        self.assertEqual(client.post(URL, {'monthly_ctc': '15000'}, format='json').status_code, 403)


class MonthlyCtcSaveTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.client.force_authenticate(make_user('monthly-admin@example.com', is_superuser=True))
        self.employee = make_user('monthly-employee@example.com', employee_id='E1226901')

    def test_salary_setup_save_accepts_monthly_ctc(self):
        response = self.client.post(reverse('employee-salary-list'), {
            'employee': str(self.employee.id), 'monthly_ctc': '15000', 'effective_from': '2026-12-01', 'pf_mode': 'capped',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        config = EmployeeSalaryConfig.objects.get(employee=self.employee, is_active=True)
        self.assertEqual((config.annual_ctc, config.monthly_ctc), (Decimal('180000.00'), Decimal('15000')))

    def test_zero_monthly_ctc_is_refused(self):
        response = self.client.post(reverse('employee-salary-list'), {
            'employee': str(self.employee.id), 'monthly_ctc': '0', 'effective_from': '2026-12-01',
        }, format='json')
        self.assertEqual(response.status_code, 400)

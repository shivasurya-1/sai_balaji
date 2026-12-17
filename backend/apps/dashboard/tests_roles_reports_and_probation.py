"""Stage 3 tests: Management & Regional Admin report access, regional dashboard KPI & probation count, audit, payslip template."""
from datetime import date, timedelta
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.factories import make_role, make_user
from apps.accounts.tests_employee_scope import make_branch
from apps.branch.models import Region
from apps.dashboard.services_reports import reports_for
from apps.dashboard.views.overview import HRKPIView
from apps.payroll.models import EmployeeSalaryConfig, PayrollSettings, SalaryComponent, SalaryStructure
from apps.payroll.views.payslips import MyPayslipsView
from core.access import SCOPE_BRANCH, SCOPE_COMPANY, SCOPE_REGION
from core.audit_middleware import AUDITED_VIEW_MODULES


class Stage3RoleReportsKpiAndTemplateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.region = Region.objects.create(code='S3-SOUTH', name='Stage3 South Region')
        cls.b1 = make_branch('S3-HYD', 'Stage3 Hyderabad')
        cls.b2 = make_branch('S3-BLR', 'Stage3 Bengaluru')
        cls.b1.region = cls.region
        cls.b2.region = cls.region
        cls.b1.save(update_fields=['region'])
        cls.b2.save(update_fields=['region'])

        cls.mgmt_role = make_role(
            's3_mgmt',
            permission_codenames=['dashboard.view_company_wide', 'reports.view', 'reports.export', 'employees.view', 'attendance.view', 'leave.view'],
        )
        cls.reg_role = make_role(
            's3_reg',
            permission_codenames=['branches.view', 'employees.view', 'attendance.view', 'leave.view', 'reports.view'],
        )
        cls.branch_admin_role = make_role(
            's3_ba',
            permission_codenames=['leave.view', 'leave.approve', 'employees.view', 'attendance.view'],
        )
        cls.emp_role = make_role('s3_emp', permission_codenames=['payroll.view_own'])

        from apps.accounts.models import Placement
        cls.mgmt = make_user('s3.mgmt@example.com', employee_id='S3001', role=cls.mgmt_role)
        cls.regional = make_user(
            's3.reg@example.com', employee_id='S3002', role=cls.reg_role,
            branch=cls.b1.branch_name, branch_fk=cls.b1,
        )
        cls.branch_admin = make_user(
            's3.ba@example.com', employee_id='S3003', role=cls.branch_admin_role,
            branch=cls.b1.branch_name, branch_fk=cls.b1,
        )
        for emp, scope in ((cls.mgmt, SCOPE_COMPANY), (cls.regional, SCOPE_REGION), (cls.branch_admin, SCOPE_BRANCH)):
            seat = Placement.objects.filter(employee=emp).first().position
            seat.data_scope = scope
            seat.save(update_fields=['data_scope'])
        cls.probationer_b2 = make_user(
            's3.prob@example.com', employee_id='S3004', role=cls.emp_role,
            branch=cls.b2.branch_name, branch_fk=cls.b2,
            date_of_joining=date.today() - timedelta(days=30),
        )

    def test_management_and_regional_admin_report_visibility(self):
        mgmt_keys = {r.key for r in reports_for(self.mgmt)}
        self.assertTrue({'employees', 'attendance', 'attendance_period', 'leave', 'leave_balances'} <= mgmt_keys)
        # Pay reports need payroll.view itself, which the Management preset does not hold (decision 7 Dec 2026).
        self.assertFalse({'lop', 'pf_esi', 'payroll_register', 'loan_balances'} & mgmt_keys)

        reg_keys = {r.key for r in reports_for(self.regional)}
        self.assertTrue({'employees', 'attendance', 'attendance_period', 'leave', 'leave_balances'} <= reg_keys)
        # Regional Admin and Branch Admin MUST NOT see payroll reports.
        self.assertNotIn('payroll_register', reg_keys)
        self.assertNotIn('pf_esi', reg_keys)
        ba_keys = {r.key for r in reports_for(self.branch_admin)}
        self.assertNotIn('payroll_register', ba_keys)
        self.assertNotIn('loan_balances', ba_keys)

    def test_hr_kpi_returns_real_probation_count_across_region(self):
        cache.clear()
        factory = APIRequestFactory()
        req = factory.get('/api/dashboard/hr/kpis/')
        force_authenticate(req, user=self.regional)
        resp = HRKPIView.as_view()(req)
        self.assertEqual(resp.status_code, 200)
        # Regional Admin's scope covers BOTH b1 and b2, so probationer in b2 is counted!
        self.assertGreaterEqual(resp.data['data']['employees_on_probation'], 1)

    def test_audit_middleware_covers_payroll_and_attendance_config_modules(self):
        for mod in (
            'apps.payroll.views.settings', 'apps.payroll.views.statutory',
            'apps.payroll.views.tax_config', 'apps.payroll.views.payroll_import',
            'apps.attendance.views.working_hours', 'apps.attendance.views.punch_rules',
        ):
            self.assertIn(mod, AUDITED_VIEW_MODULES)

    def test_my_payslips_on_request_includes_salary_structure_template(self):
        PayrollSettings.objects.update_or_create(defaults={'payslip_access': PayrollSettings.PAYSLIP_ACCESS_ON_REQUEST})
        struct = SalaryStructure.objects.create(name='S3 Site Engineer Template', is_active=True)
        SalaryComponent.objects.create(structure=struct, name='Basic', component_type='earning', calculation_type='percentage_of_ctc', value=Decimal('60'), order=1)
        SalaryComponent.objects.create(structure=struct, name='HRA', component_type='earning', calculation_type='percentage_of_basic', value=Decimal('40'), order=2)
        EmployeeSalaryConfig.objects.create(
            employee=self.probationer_b2, annual_ctc=Decimal('360000'),
            salary_structure=struct, effective_from=date(2026, 1, 1), is_active=True,
        )
        factory = APIRequestFactory()
        req = factory.get('/api/payroll/my-payslips/')
        force_authenticate(req, user=self.probationer_b2)
        resp = MyPayslipsView.as_view()(req)
        self.assertEqual(resp.status_code, 200)
        tpl = resp.data['data']['salary_template']
        self.assertEqual(tpl['structure_name'], 'S3 Site Engineer Template')
        self.assertEqual(tpl['earnings'], ['Basic', 'HRA'])
        self.assertIn('Provident Fund (PF)', tpl['deductions'])


class PerformanceOverviewProbationDueTests(TestCase):
    """The performance overview's "Probation reviews" row uses the company probation rule (Settings → Leave rules, 200 days for
    Sai Balaji), the same end date leave and payroll use, not the per-person month count."""

    def test_due_date_follows_the_company_probation_days(self):
        from apps.dashboard.views.module_overviews import PerformanceOverviewView
        from apps.hrms.models_leave_rules import LeaveRuleSettings
        from apps.performance.models import ReviewCycle
        from apps.performance.models_cycles import ReviewSettings
        today = date.today()
        LeaveRuleSettings.current()
        LeaveRuleSettings.objects.update(probation_days=200)
        ReviewCycle.objects.create(name='Cycle', period_start=today - timedelta(days=30), period_end=today + timedelta(days=30),
                                   self_review_due=today + timedelta(days=10), manager_review_due=today + timedelta(days=20),
                                   status='active')
        admin = make_user('perf.admin@example.com', is_superuser=True, full_name='Perf Admin', employment_status='active')
        joined = today - timedelta(days=150)
        ReviewSettings.current()
        ReviewSettings.objects.update(probation_reviews_from=joined)
        make_user('veteran@example.com', full_name='Ten Years Here', date_of_joining=today - timedelta(days=3650), employment_status='probation')
        make_user('probationer@example.com', full_name='New Joiner', date_of_joining=joined,
                  employment_status='probation', probation_period_months=3)
        request = APIRequestFactory().get('/dashboard/module/performance-overview/')
        force_authenticate(request, user=admin)
        response = PerformanceOverviewView.as_view()(request)
        self.assertEqual(response.status_code, 200)
        rows = [row for row in response.data['data']['overview_rows'] if row['name'] == 'Probation reviews']
        self.assertEqual(len(rows), 1)
        due = joined + timedelta(days=199)
        self.assertEqual(rows[0]['status_label'], f"Due {due.day} {due.strftime('%b')}")

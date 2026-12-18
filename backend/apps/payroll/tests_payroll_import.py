"""Phase 4 tests: Bulk Employee Salary/CTC Import and Monthly/Prior Payroll Sheet Import."""
import datetime
import io
from decimal import Decimal

import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.factories import make_role, make_user
from apps.payroll.models import EmployeePayslip, EmployeeSalaryConfig, PayrollCycle, SalaryStructure
from apps.payroll.views.payroll_import import (
    CyclePayslipBulkImportView,
    CyclePayslipImportTemplateView,
    SalaryBulkImportView,
    SalaryImportTemplateView,
)


def _xlsx_upload(filename: str, rows: list[list]) -> SimpleUploadedFile:
    wb = openpyxl.Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return SimpleUploadedFile(
        filename,
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


class PayrollImportHubTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_role = make_role('p4_admin', permissions=['payroll.view', 'payroll.edit'])
        cls.admin = make_user('p4.admin@example.com', role=cls.admin_role, is_superuser=True)
        cls.emp_role = make_role('p4_emp')
        cls.emp1 = make_user('p4.emp1@example.com', role=cls.emp_role, full_name='Alpha Emp', employee_id='P4001')
        cls.emp2 = make_user('p4.emp2@example.com', role=cls.emp_role, full_name='Beta Emp', employee_id='P4002')
        cls.structure = SalaryStructure.objects.create(name='P4 Standard', is_default=True)

    def test_salary_template_dry_run_and_atomic_commit(self):
        factory = APIRequestFactory()
        tmpl_req = factory.get('/api/payroll/salary-setup/import-template/')
        force_authenticate(tmpl_req, user=self.admin)
        tmpl_resp = SalaryImportTemplateView.as_view()(tmpl_req)
        self.assertEqual(tmpl_resp.status_code, 200)
        self.assertTrue(tmpl_resp.content.startswith(b'PK'))

        upload = _xlsx_upload('salaries.xlsx', [
            ['Employee Code *', 'Annual CTC *', 'Effective From *', 'Salary Structure', 'PF Mode', 'ESI Mode', 'Reason'],
            ['P4001', 600000, '2026-04-01', 'P4 Standard', 'both_actual', 'state', 'initial'],
            ['P4002', 420000, '2026-04-01', '', 'capped', 'not_applicable', 'increment'],
        ])

        # Dry run creates 0 rows.
        dry_req = factory.post('/api/payroll/salary-setup/bulk-import/?dry_run=1', {'file': upload}, format='multipart')
        force_authenticate(dry_req, user=self.admin)
        dry_resp = SalaryBulkImportView.as_view()(dry_req)
        self.assertEqual(dry_resp.status_code, 200)
        self.assertEqual(dry_resp.data['data']['valid_count'], 2)
        self.assertEqual(EmployeeSalaryConfig.objects.filter(employee=self.emp1).count(), 0)

        # Commit creates both rows atomically.
        upload.seek(0)
        commit_req = factory.post('/api/payroll/salary-setup/bulk-import/', {'file': upload}, format='multipart')
        force_authenticate(commit_req, user=self.admin)
        commit_resp = SalaryBulkImportView.as_view()(commit_req)
        self.assertEqual(commit_resp.status_code, 201)
        cfg1 = EmployeeSalaryConfig.objects.get(employee=self.emp1, is_active=True)
        self.assertEqual(cfg1.annual_ctc, Decimal('600000.00'))
        self.assertEqual(cfg1.pf_mode, EmployeeSalaryConfig.PF_MODE_BOTH_ACTUAL)

    def test_salary_import_reads_a_monthly_ctc_column(self):
        # The template now asks for a MONTHLY CTC (stored as monthly x 12).
        factory = APIRequestFactory()
        upload = _xlsx_upload('monthly.xlsx', [
            ['Employee Code *', 'Monthly CTC *', 'Effective From (YYYY-MM-DD) *'],
            ['P4001', 15000, '2026-04-01'],
        ])
        request = factory.post('/api/payroll/salary-setup/bulk-import/', {'file': upload}, format='multipart')
        force_authenticate(request, user=self.admin)
        response = SalaryBulkImportView.as_view()(request)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(EmployeeSalaryConfig.objects.get(employee=self.emp1, is_active=True).annual_ctc, Decimal('180000.00'))

    def test_salary_import_rejects_whole_batch_on_any_row_error(self):
        factory = APIRequestFactory()
        bad = _xlsx_upload('bad_salaries.xlsx', [
            ['Employee Code', 'Annual CTC', 'Effective From'],
            ['P4001', 500000, '2026-04-01'],
            ['NO_SUCH_EMP', 500000, '2026-04-01'],
        ])
        req = factory.post('/api/payroll/salary-setup/bulk-import/', {'file': bad}, format='multipart')
        force_authenticate(req, user=self.admin)
        resp = SalaryBulkImportView.as_view()(req)
        self.assertEqual(resp.status_code, 400)
        # Atomic fail-proof: P4001 was NOT half-imported.
        self.assertEqual(EmployeeSalaryConfig.objects.filter(employee=self.emp1).count(), 0)

    def test_payslip_sheet_import_and_paid_cycle_protection(self):
        cycle = PayrollCycle.objects.create(
            cycle_start=datetime.date(2026, 4, 25), cycle_end=datetime.date(2026, 5, 24),
            pay_date=datetime.date(2026, 5, 31), status=PayrollCycle.STATUS_DRAFT, created_by=self.admin,
        )
        factory = APIRequestFactory()
        t_req = factory.get(f'/api/payroll/cycles/{cycle.pk}/import-template/')
        force_authenticate(t_req, user=self.admin)
        t_resp = CyclePayslipImportTemplateView.as_view()(t_req, cycle_pk=cycle.pk)
        self.assertEqual(t_resp.status_code, 200)

        sheet = _xlsx_upload('may_payroll.xlsx', [
            ['Employee Code', 'Basic', 'HRA', 'Special Allowance', 'PF Employee', 'PF Employer', 'PT Deduction', 'Income Tax (TDS)'],
            ['P4001', 16200, 8100, 2700, 1944, 3000, 200, 0],
        ])
        dry_req = factory.post(f'/api/payroll/cycles/{cycle.pk}/import-payslips/?dry_run=1', {'file': sheet}, format='multipart')
        force_authenticate(dry_req, user=self.admin)
        dry_resp = CyclePayslipBulkImportView.as_view()(dry_req, cycle_pk=cycle.pk)
        self.assertEqual(dry_resp.status_code, 200)
        self.assertEqual(dry_resp.data['data']['preview'][0]['net_pay'], '24856.00')
        self.assertEqual(EmployeePayslip.objects.filter(cycle=cycle).count(), 0)

        sheet.seek(0)
        commit_req = factory.post(f'/api/payroll/cycles/{cycle.pk}/import-payslips/', {'file': sheet}, format='multipart')
        force_authenticate(commit_req, user=self.admin)
        commit_resp = CyclePayslipBulkImportView.as_view()(commit_req, cycle_pk=cycle.pk)
        self.assertEqual(commit_resp.status_code, 201)
        ps = EmployeePayslip.objects.get(cycle=cycle, employee=self.emp1)
        self.assertEqual(ps.gross_earnings, Decimal('27000.00'))
        self.assertEqual(ps.net_pay, Decimal('24856.00'))
        cycle.refresh_from_db()
        self.assertEqual(cycle.status, PayrollCycle.STATUS_PAYSLIPS_GENERATED)

        # Finalized / paid cycles must reject imports.
        cycle.status = PayrollCycle.STATUS_PAID
        cycle.save(update_fields=['status'])
        sheet.seek(0)
        paid_req = factory.post(f'/api/payroll/cycles/{cycle.pk}/import-payslips/', {'file': sheet}, format='multipart')
        force_authenticate(paid_req, user=self.admin)
        paid_resp = CyclePayslipBulkImportView.as_view()(paid_req, cycle_pk=cycle.pk)
        self.assertEqual(paid_resp.status_code, 400)

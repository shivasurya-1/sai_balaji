"""Sai Balaji reports: payroll register / PF-ESI / LOP / loans in the person's scope, with totals, as CSV, Excel or PDF."""
import datetime
import io
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, Position
from apps.accounts.tests_data_scope import _branch
from apps.payroll.models import EmployeeLoan, LoanType
from apps.payroll.tests_payslip_explain import _make_cycle, _make_payslip
from core.access import SCOPE_BRANCH, current_seat


def _as(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


class PayrollReportTests(TestCase):
    def setUp(self):
        cache.clear()
        home, other = _branch('Reports Home'), _branch('Reports Other')
        self.hr = make_user('repp-hr@example.com', employee_id='RP001', branch=home.branch_name, branch_fk=home,
                            role=make_role('repp_hr', permission_codenames=['payroll.view']))
        Position.objects.filter(pk=current_seat(self.hr).pk).update(data_scope=SCOPE_BRANCH)
        self.local = make_user('repp-local@example.com', employee_id='RP002', branch=home.branch_name, branch_fk=home)
        self.far = make_user('repp-far@example.com', employee_id='RP003', branch=other.branch_name, branch_fk=other)
        cycle = _make_cycle(datetime.date(2026, 10, 21), self.hr)
        _make_payslip(self.local, cycle, lop_days=Decimal('2.0'), lop_deduction=Decimal('3000'))
        _make_payslip(self.far, cycle)
        loan_type = LoanType.objects.create(name='Salary advance') if not LoanType.objects.exists() else LoanType.objects.first()
        EmployeeLoan.objects.create(employee=self.local, loan_type=loan_type, principal_amount=Decimal('30000'), tenure_months=6,
                                    disbursement_date=datetime.date(2026, 9, 1), outstanding_balance=Decimal('20000'),
                                    monthly_installment=Decimal('5000'))

    def _preview(self, key, user=None, **query):
        return _as(user or self.hr).get(f'/api/dashboard/reports/{key}/preview/', query)

    def test_register_is_scoped_and_ends_with_totals(self):
        data = self._preview('payroll_register').data['data']
        self.assertEqual([row[0] for row in data['rows']], ['RP002', 'Total'])          # the other branch is left out
        net = data['headers'].index('Net pay')
        self.assertEqual(Decimal(str(data['rows'][-1][net])), Decimal('54000'))

    def test_lop_lists_only_people_with_loss_of_pay(self):
        rows = self._preview('lop').data['data']['rows']
        self.assertEqual(rows[0][0], 'RP002')
        self.assertEqual(Decimal(str(rows[0][-1])), Decimal('3000'))

    def test_loan_balances_show_repaid_and_outstanding(self):
        admin = make_user('repp-admin@example.com', employee_id='RP009',
                          role=make_role('repp_admin', permission_codenames=['payroll.view', 'settings.edit']))
        self.assertEqual(self._preview('loan_balances', status='active').status_code, 403)   # payroll rights alone: not Admin
        data = self._preview('loan_balances', user=admin, status='active').data['data']
        row = data['rows'][0]
        self.assertEqual((Decimal(str(row[data['headers'].index('Repaid')])), Decimal(str(row[data['headers'].index('Outstanding')]))),
                         (Decimal('10000'), Decimal('20000')))

    def test_payroll_reports_need_payroll_view(self):
        self.assertEqual(self._preview('pf_esi', user=self.local).status_code, 403)

    def test_excel_and_pdf_downloads(self):
        from openpyxl import load_workbook
        excel = _as(self.hr).get('/api/dashboard/reports/pf_esi/download/', {'file_type': 'xlsx'})
        self.assertEqual(excel.status_code, 200)
        self.assertTrue(excel['Content-Disposition'].endswith('.xlsx"'))
        sheet = load_workbook(io.BytesIO(excel.content)).active
        self.assertEqual(sheet['A2'].value, 'RP002')
        self.assertIsInstance(sheet['F2'].value, (int, float))                        # money stays a number in Excel
        pdf = _as(self.hr).get('/api/dashboard/reports/payroll_register/download/', {'file_type': 'pdf'})
        self.assertEqual((pdf.status_code, pdf.content[:4]), (200, b'%PDF'))
        self.assertEqual(_as(self.hr).get('/api/dashboard/reports/pf_esi/download/', {'file_type': 'doc'}).status_code, 400)
        self.assertEqual(AuditLog.objects.filter(action='report_downloaded', user=self.hr).count(), 2)

    def test_cycle_filter_offers_the_cycles(self):
        catalog = _as(self.hr).get('/api/dashboard/reports/').data['data']['reports']
        cycle_filter = next(entry for entry in catalog if entry['key'] == 'payroll_register')['filters'][0]
        self.assertEqual(len(cycle_filter['options']), 2)                                 # 'Latest' + the one cycle

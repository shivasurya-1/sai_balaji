"""The salary statement download: the client's "Statement With Deductions" layout, filled from the cycle's payslips."""
import datetime
import io
from decimal import Decimal

import openpyxl
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, Company
from apps.payroll.engine.legacy import LOAN_RECOVERY_LABEL
from apps.payroll.models import EmployeePayslip, EmployeeSalaryConfig, PayrollCycle

_count = [0]


def _person(**extra):
    _count[0] += 1
    return make_user(f'statement{_count[0]}@example.com', employee_id=f'ST{_count[0]:04d}', **extra)


class SalaryStatementTests(TestCase):
    def setUp(self):
        Company.objects.create(company_name='Example Builders Pvt Ltd')
        self.admin = _person(is_superuser=True)
        self.employee = _person(full_name='Asha Example', department='Accounts')
        EmployeeSalaryConfig.objects.create(employee=self.employee, annual_ctc=Decimal('300000'),
                                            effective_from=datetime.date(2025, 4, 1), pf_mode='employee_actual')
        self.cycle = PayrollCycle.objects.create(
            cycle_start=datetime.date(2026, 11, 21), cycle_end=datetime.date(2026, 12, 20),
            pay_date=datetime.date(2026, 12, 31), created_by=self.admin, status=PayrollCycle.STATUS_PAYSLIPS_GENERATED,
        )
        # Fixed 25,000 = 15,000 Basic + 5,000 HRA + 2,500 Allowances + 2,500 Other Allowances; 2 of 30 days unpaid.
        EmployeePayslip.objects.create(
            cycle=self.cycle, employee=self.employee, annual_ctc=Decimal('300000'), monthly_ctc=Decimal('25000'),
            basic=Decimal('15000'), hra=Decimal('5000'),
            other_earnings={'Allowances': 2500.0, 'Other Allowances': 2500.0}, gross_earnings=Decimal('25000'),
            total_working_days=30, lop_days=Decimal('2'), lop_deduction=Decimal('1667'),
            pf_wage_base=Decimal('14000'), pf_employee=Decimal('1680'), pf_employer=Decimal('1680'),
            pt_deduction=Decimal('200'), lwf_employee=Decimal('2'), other_deductions={LOAN_RECOVERY_LABEL: 1000.0},
            total_deductions=Decimal('4549'), net_pay=Decimal('20451'),
        )
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.url = f'/api/payroll/cycles/{self.cycle.id}/salary-statement/'

    def _sheet(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200, response.content[:300])
        self.assertIn('Salary_Statement_12-2026', response['Content-Disposition'])
        return openpyxl.load_workbook(io.BytesIO(response.content))['Statement With Deductions']

    def test_title_and_headers_follow_the_sheet(self):
        sheet = self._sheet()
        self.assertEqual(sheet['A1'].value, 'Example Builders Pvt Ltd')
        self.assertEqual(sheet['A3'].value, 'SALARY STATEMENT')
        self.assertEqual((sheet['W4'].value, sheet['AA4'].value), ('MONTH', 'DEC 2026'))
        self.assertEqual(sheet['AA5'].value, 30)
        self.assertEqual([sheet[f'{c}7'].value for c in ('B', 'C', 'E', 'W', 'AB', 'AD', 'AK')],
                         ['Employee Name', 'PF DEBIT MAXIMUM', 'Employee Code', 'Basic +DA', 'Employee PF', 'PT',
                          'Sal Adv Monthly instalment'])
        self.assertEqual([sheet[f'{c}6'].value for c in ('N', 'O', 'R', 'AA', 'AM', 'AP')],
                         ['CTC 2026', 'EPS WAGES', 'Gross Salary', 'Earning Salary', 'Net Payable', 'Attendance'])
        self.assertEqual(sheet['A8'].value, 'ACCOUNTS')

    def test_employee_row_figures(self):
        sheet = self._sheet()
        value = {letter: sheet[f'{letter}9'].value for letter in (
            'B', 'C', 'E', 'M', 'N', 'O', 'P', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z', 'AA', 'AB', 'AD', 'AG',
            'AI', 'AK', 'AM', 'AN', 'AO', 'AP', 'AQ')}
        self.assertEqual((value['B'], value['C'], value['E']), ('Asha Example', 'Y', self.employee.employee_id))
        self.assertEqual((value['M'], value['N'], value['O'], value['P']), (25000, 25000, 14000, 1680))
        self.assertEqual([value[c] for c in ('R', 'S', 'T', 'U', 'V')], [25000, 15000, 5000, 2500, 2500])
        # Earned = ROUND(fixed x 28 / 30) per component; Earning Salary = fixed gross less loss of pay.
        self.assertEqual([value[c] for c in ('W', 'X', 'Y', 'Z')], [14000, 4667, 2333, 2333])
        self.assertEqual(value['AA'], 23333)
        self.assertEqual((value['AB'], value['AD'], value['AQ']), (1680, 200, 2))      # LWF lands in Other Deductions
        self.assertEqual(value['AG'], 1882)
        self.assertEqual((value['AI'], value['AK'], value['AM']), (21451, 1000, 20451))  # AM = the payslip's net pay
        self.assertEqual((value['AN'], value['AO'], value['AP']), (25013, 25000, 28))
        self.assertEqual(sheet['B10'].value, 'TOTAL')
        self.assertEqual(sheet['AM10'].value, 20451)

    def test_download_is_audit_logged(self):
        self._sheet()
        self.assertTrue(AuditLog.objects.filter(action='payroll_salary_statement_downloaded',
                                                object_id=str(self.cycle.id)).exists())

    def test_not_before_payslips_are_computed(self):
        PayrollCycle.objects.filter(pk=self.cycle.pk).update(status=PayrollCycle.STATUS_ATTENDANCE_APPROVED)
        self.assertEqual(self.client.get(self.url).status_code, 400)

    def test_needs_payroll_rights(self):
        outsider = APIClient()
        outsider.force_authenticate(_person(role=make_role('statement_none')))
        self.assertEqual(outsider.get(self.url).status_code, 403)

"""Expenses are approved by Head Office HR and paid separately from salary: mark-paid, the audit row on every decision,
and a paid expense never reaching a payslip."""
import datetime
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog
from apps.hrms.models import Expense
from apps.payroll.models import PayrollSettings

_count = [0]


def _person(**extra):
    _count[0] += 1
    return make_user(f'exppay{_count[0]}@example.com', employee_id=f'EP{_count[0]:04d}', **extra)


class ExpensePaidSeparatelyTests(TestCase):
    def setUp(self):
        self.employee = _person()
        self.hr = _person(is_superuser=True)
        self.client = APIClient()
        self.client.force_authenticate(self.hr)
        self.expense = Expense.objects.create(employee=self.employee, expense_number=9001, title='Site travel',
                                              category='travel', amount=Decimal('1200.00'),
                                              expense_date=datetime.date(2026, 11, 20))

    def _mark_paid(self, **body):
        return self.client.post('/api/expenses/9001/mark-paid/', {'reference': 'UTR123', **body}, format='json')

    def test_approve_is_audited_then_paid_once(self):
        self.assertEqual(self._mark_paid().status_code, 409)               # not approved yet
        decided = self.client.patch('/api/expenses/9001/', {'status': 'approved'}, format='json')
        self.assertEqual(decided.status_code, 200, decided.content)
        self.assertTrue(AuditLog.objects.filter(action='expense_approved', object_id=str(self.expense.pk)).exists())
        self.assertEqual(self.client.post('/api/expenses/9001/mark-paid/', {}, format='json').status_code, 400)  # reference needed
        future = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
        self.assertEqual(self._mark_paid(paid_on=future).status_code, 400)
        paid = self._mark_paid(paid_on='2026-11-25')
        self.assertEqual(paid.status_code, 200, paid.content)
        self.assertEqual(paid.json()['data']['payment_reference'], 'UTR123')
        self.assertTrue(AuditLog.objects.filter(action='expense_paid', object_id=str(self.expense.pk)).exists())
        self.assertEqual(self._mark_paid().status_code, 409)               # already paid

    def test_paid_expense_is_not_added_to_a_payslip(self):
        from apps.payroll.tests_payslip_explain import _make_cycle, _make_payslip
        from apps.payroll.views.payslips import _apply_expense_ids
        self.expense.status = 'approved'
        self.expense.save(update_fields=['status'])
        self.assertEqual(self._mark_paid().status_code, 200)
        payslip = _make_payslip(self.employee, _make_cycle(datetime.date(2026, 11, 1), self.hr))
        self.assertEqual(_apply_expense_ids(payslip, [self.expense.id]), 0)
        self.expense.refresh_from_db()
        self.assertIsNone(self.expense.disbursed_in_payslip_id)

    def test_people_without_expense_approval_cannot_mark_paid(self):
        self.expense.status = 'approved'
        self.expense.save(update_fields=['status'])
        viewer = APIClient()
        viewer.force_authenticate(_person(role=make_role('exppay_viewer', permission_codenames=['expenses.view'])))
        self.assertEqual(viewer.post('/api/expenses/9001/mark-paid/', {'reference': 'X'}, format='json').status_code, 403)

    def test_new_installations_pay_expenses_separately(self):
        self.assertFalse(PayrollSettings().enable_reimbursements)

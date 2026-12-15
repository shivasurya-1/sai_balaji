"""An employee asks for a loan / salary advance; Admin approves and sets the EMI, which creates the loan (or declines)."""
from decimal import Decimal

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.payroll.models import EmployeeLoan, LoanRequest

_count = [0]


def _person(**extra):
    _count[0] += 1
    return make_user(f'loanreq{_count[0]}@example.com', employee_id=f'LQ{_count[0]:04d}', **extra)


@override_settings(LOAN_REQUESTS_ENABLED=True)
class LoanRequestFlowTests(TestCase):
    def setUp(self):
        self.employee = _person()
        self.admin = _person(is_superuser=True)
        self.viewer = _person(role=make_role('loanreq_viewer', permission_codenames=['payroll.view']))
        self.employee_client = APIClient()
        self.employee_client.force_authenticate(self.employee)
        self.admin_client = APIClient()
        self.admin_client.force_authenticate(self.admin)

    def _ask(self, amount='30000', installment='5000'):
        return self.employee_client.post('/api/payroll/my-loan-requests/', {'amount': amount, 'reason': 'House repair',
                                                                            'requested_installment': installment}, format='json')

    def test_admin_approves_with_the_emi_and_the_loan_is_created(self):
        asked = self._ask()
        self.assertEqual(asked.status_code, 201, asked.content)
        self.assertEqual(self._ask().status_code, 400)                 # one waiting request at a time
        request_id = asked.json()['data']['id']
        self.assertEqual(self.admin_client.get('/api/payroll/loan-requests/?status=pending').json()['data']['count'], 1)
        approved = self.admin_client.post(f'/api/payroll/loan-requests/{request_id}/approve/',
                                          {'monthly_installment': '6000', 'disbursement_date': '2026-12-01'}, format='json')
        self.assertEqual(approved.status_code, 200, approved.content)
        loan = EmployeeLoan.objects.get(employee=self.employee)
        self.assertEqual((loan.principal_amount, loan.monthly_installment, loan.tenure_months), (Decimal('30000.00'), Decimal('6000.00'), 5))
        self.assertEqual(LoanRequest.objects.get(pk=request_id).loan_id, loan.id)
        again = self.admin_client.post(f'/api/payroll/loan-requests/{request_id}/approve/',
                                       {'monthly_installment': '6000', 'disbursement_date': '2026-12-01'}, format='json')
        self.assertEqual(again.status_code, 400)                       # decided once

    def test_decline_needs_a_reason_and_viewers_cannot_decide(self):
        request_id = self._ask().json()['data']['id']
        viewer_client = APIClient()
        viewer_client.force_authenticate(self.viewer)
        self.assertEqual(viewer_client.post(f'/api/payroll/loan-requests/{request_id}/reject/', {'note': 'No'}, format='json').status_code, 403)
        self.assertEqual(self.admin_client.post(f'/api/payroll/loan-requests/{request_id}/reject/', {'note': ''}, format='json').status_code, 400)
        declined = self.admin_client.post(f'/api/payroll/loan-requests/{request_id}/reject/', {'note': 'Advance limit reached'}, format='json')
        self.assertEqual(declined.status_code, 200)
        self.assertFalse(EmployeeLoan.objects.filter(employee=self.employee).exists())

    def test_employee_can_cancel_while_waiting(self):
        request_id = self._ask().json()['data']['id']
        self.assertEqual(self.employee_client.post(f'/api/payroll/my-loan-requests/{request_id}/cancel/').status_code, 200)
        self.assertEqual(LoanRequest.objects.get(pk=request_id).status, LoanRequest.STATUS_CANCELLED)

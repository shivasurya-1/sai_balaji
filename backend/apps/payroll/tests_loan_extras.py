"""Tests for loan summary KPIs, scoped activity logs, loan types CRUD, and employee self-service loans."""
from decimal import Decimal

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.payroll.models import LoanType

_counter = [0]


def _person(**extra):
    _counter[0] += 1
    return make_user(f'loanextra{_counter[0]}@example.com', employee_id=f'LE{_counter[0]:04d}', **extra)


@override_settings(LOAN_REQUESTS_ENABLED=True)
class LoanExtrasApiTests(TestCase):
    def setUp(self):
        self.admin = _person(is_superuser=True, is_staff=True)
        self.employee = _person()
        self.viewer = _person(role=make_role('loan_extra_viewer', permission_codenames=['payroll.view']))
        self.admin_client = APIClient()
        self.admin_client.force_authenticate(self.admin)
        self.emp_client = APIClient()
        self.emp_client.force_authenticate(self.employee)

    def test_summary_logs_and_my_loans_follow_full_request_to_foreclose_lifecycle(self):
        req_res = self.emp_client.post('/api/payroll/my-loan-requests/', {
            'amount': '15000', 'reason': 'Medical bill', 'requested_installment': '5000',
        }, format='json')
        self.assertEqual(req_res.status_code, 201, req_res.content)
        req_id = req_res.json()['data']['id']

        summary = self.admin_client.get('/api/payroll/loans/summary/').json()['data']
        self.assertEqual(summary['pending_requests'], 1)
        self.assertEqual(summary['active_loans'], 0)

        approve_res = self.admin_client.post(f'/api/payroll/loan-requests/{req_id}/approve/', {
            'monthly_installment': '5000', 'disbursement_date': '2026-10-01', 'note': 'Approved for 3 months',
        }, format='json')
        self.assertEqual(approve_res.status_code, 200, approve_res.content)
        loan_id = approve_res.json()['data']['loan']
        self.assertIsNotNone(loan_id)

        # Employee sees their own approved loan with its full EMI schedule
        my_loans = self.emp_client.get('/api/payroll/my-loans/').json()['data']
        self.assertEqual(len(my_loans), 1)
        self.assertEqual(my_loans[0]['id'], loan_id)
        self.assertEqual(len(my_loans[0]['schedule']), 3)
        self.assertEqual(Decimal(my_loans[0]['outstanding_balance']), Decimal('15000.00'))

        # Postpone first EMI and foreclose
        first_emi_id = my_loans[0]['schedule'][0]['id']
        postpone_res = self.admin_client.post(f'/api/payroll/loans/emis/{first_emi_id}/postpone/')
        self.assertEqual(postpone_res.status_code, 200)
        foreclose_res = self.admin_client.post(f'/api/payroll/loans/{loan_id}/foreclose/')
        self.assertEqual(foreclose_res.status_code, 200)

        # Per-loan logs include both the originating request events AND loan events
        detail_logs = self.admin_client.get(f'/api/payroll/loans/{loan_id}/logs/').json()['data']
        actions = [entry['action'] for entry in detail_logs]
        self.assertIn('loan_requested', actions)
        self.assertIn('loan_request_approved', actions)
        self.assertIn('loan_emi_postponed', actions)
        self.assertIn('loan_foreclosed', actions)

        # Global logs endpoint paginates and filters by action
        all_logs = self.admin_client.get('/api/payroll/loans/logs/?action=loan_foreclosed').json()['data']
        self.assertEqual(all_logs['count'], 1)
        self.assertEqual(all_logs['results'][0]['action'], 'loan_foreclosed')

    def test_loan_types_create_update_and_permissions(self):
        viewer_client = APIClient()
        viewer_client.force_authenticate(self.viewer)
        denied = viewer_client.post('/api/payroll/loan-types/', {
            'code': 'EMERGENCY', 'name': 'Emergency Loan', 'interest_type': 'simple', 'interest_rate': '6.00',
            'max_amount': '50000', 'max_tenure_months': 12,
        }, format='json')
        self.assertEqual(denied.status_code, 403)

        created = self.admin_client.post('/api/payroll/loan-types/', {
            'code': 'emergency', 'name': 'Emergency Loan', 'interest_type': 'simple', 'interest_rate': '6.50',
            'max_amount': '50000', 'max_tenure_months': 12,
        }, format='json')
        self.assertEqual(created.status_code, 201, created.content)
        type_data = created.json()['data']
        self.assertEqual(type_data['code'], 'EMERGENCY')

        updated = self.admin_client.patch(f"/api/payroll/loan-types/{type_data['id']}/", {
            'interest_rate': '5.00', 'is_active': False,
        }, format='json')
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertFalse(updated.json()['data']['is_active'])

        # Default SALARY_ADVANCE is ensured on GET and cannot be deactivated
        listed = self.admin_client.get('/api/payroll/loan-types/?include_inactive=1')
        self.assertEqual(listed.status_code, 200)
        salary_advance = LoanType.objects.get(code='SALARY_ADVANCE')
        guard = self.admin_client.patch(f'/api/payroll/loan-types/{salary_advance.id}/', {'is_active': False}, format='json')
        self.assertEqual(guard.status_code, 400)

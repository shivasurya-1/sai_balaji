"""An employee must never see a payslip that is still a draft: list, PDF, acknowledge, query and tax-form helpers."""
from __future__ import annotations

import datetime
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.payroll.models import EmployeePayslip, PayrollCycle, PayrollSettings


def _make_payslip(employee, created_by, month: int, status: str) -> EmployeePayslip:
    cycle = PayrollCycle.objects.create(
        cycle_start=datetime.date(2026, month, 1),
        cycle_end=datetime.date(2026, month, 28),
        pay_date=datetime.date(2026, month, 28),
        created_by=created_by,
    )
    return EmployeePayslip.objects.create(
        cycle=cycle, employee=employee, status=status,
        annual_ctc=Decimal('360000.00'), monthly_ctc=Decimal('30000.00'),
        basic=Decimal('16200.00'), hra=Decimal('5000.00'),
        total_working_days=26,
    )


class DraftPayslipHiddenFromEmployeeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hr = make_user('release_hr@test.com', role=make_role('release_hr', permission_codenames=['payroll.view']))
        cls.employee = make_user(
            'release_emp@test.com', employee_id='REL001',
            role=make_role('release_emp', permission_codenames=['payroll.view_own']),
        )
        # These tests cover employees reading payslips themselves ('direct'); the on-request mode is in tests_payslip_requests.
        settings_row = PayrollSettings.objects.first() or PayrollSettings()
        settings_row.payslip_access = PayrollSettings.PAYSLIP_ACCESS_DIRECT
        settings_row.save()
        cls.sent = _make_payslip(cls.employee, cls.hr, 1, EmployeePayslip.STATUS_SENT)
        cls.draft = _make_payslip(cls.employee, cls.hr, 2, EmployeePayslip.STATUS_DRAFT)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.employee)

    def test_list_shows_only_released_payslips(self):
        response = self.client.get('/api/payroll/my-payslips/')
        self.assertEqual(response.status_code, 200)
        ids = {row['id'] for row in response.json()['data']['results']}
        self.assertEqual(ids, {str(self.sent.id)})

    def test_draft_pdf_is_not_found(self):
        self.assertEqual(self.client.get(f'/api/payroll/my-payslips/{self.draft.id}/pdf/').status_code, 404)

    def test_released_pdf_still_downloads(self):
        self.assertEqual(self.client.get(f'/api/payroll/my-payslips/{self.sent.id}/pdf/').status_code, 200)

    def test_draft_cannot_be_acknowledged_or_logged(self):
        self.assertEqual(self.client.post(f'/api/payroll/my-payslips/{self.draft.id}/acknowledge/').status_code, 404)
        self.assertEqual(self.client.post(f'/api/payroll/my-payslips/{self.draft.id}/log-download/').status_code, 404)

    def test_released_queryset_excludes_only_draft(self):
        self.assertNotIn(EmployeePayslip.STATUS_DRAFT, EmployeePayslip.RELEASED_STATUSES)
        released = set(EmployeePayslip.RELEASED_STATUSES)
        every_status = {value for value, _label in EmployeePayslip.STATUS_CHOICES}
        self.assertEqual(every_status - released, {EmployeePayslip.STATUS_DRAFT})

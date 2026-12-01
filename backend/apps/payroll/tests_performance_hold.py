"""Performance pay held on paid payslips, then released by HR into a later payroll month."""
import datetime
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_user
from apps.payroll.models import EmployeePayslip, PayrollAdjustment, PayrollCycle, PerformanceHoldEntry
from apps.payroll.services_performance_hold import HoldReleaseError, record_cycle_holds, release_holds

_counter = [0]


def _person(**extra):
    _counter[0] += 1
    return make_user(f'hold.person{_counter[0]}@example.com', employee_id=f'PH{_counter[0]:04d}', **extra)


def _paid_cycle_with_hold(employee, creator, held='3000', start=datetime.date(2026, 9, 21)):
    cycle = PayrollCycle.objects.create(cycle_start=start, cycle_end=start + datetime.timedelta(days=29), pay_date=start, created_by=creator)
    zero = Decimal('0')
    EmployeePayslip.objects.create(
        cycle=cycle, employee=employee, annual_ctc=Decimal('360000'), monthly_ctc=Decimal('30000'), basic=Decimal('30000'),
        hra=zero, special_allowance=zero, other_earnings={}, other_deductions={'Performance pay held': float(held)},
        reimbursements=zero, bonus=zero, gross_earnings=Decimal('30000'), total_working_days=30, lop_days=zero, lop_deduction=zero,
        pf_employee=zero, pf_employer=zero, esi_employee=zero, esi_employer=zero, pt_deduction=zero, lwf_employee=zero,
        lwf_employer=zero, income_tax=zero, adjustments_earning=zero, adjustments_deduction=zero,
        total_deductions=Decimal(held), net_pay=Decimal('30000') - Decimal(held),
    )
    return cycle


class PerformanceHoldTests(TestCase):
    def setUp(self):
        self.hr = _person()
        self.employee = _person()

    def test_paid_cycle_records_the_hold_once(self):
        cycle = _paid_cycle_with_hold(self.employee, self.hr)
        self.assertEqual(record_cycle_holds(cycle), 1)
        self.assertEqual(record_cycle_holds(cycle), 0)
        self.assertEqual(PerformanceHoldEntry.objects.get(employee=self.employee).amount, Decimal('3000.00'))

    def test_release_pays_everything_back_as_one_addition(self):
        record_cycle_holds(_paid_cycle_with_hold(self.employee, self.hr))
        record_cycle_holds(_paid_cycle_with_hold(self.employee, self.hr, held='2500', start=datetime.date(2026, 10, 21)))
        adjustment = release_holds(self.employee, datetime.date(2027, 3, 1), self.hr)
        self.assertEqual((adjustment.type, adjustment.amount), (PayrollAdjustment.ADDITION, Decimal('5500.00')))
        self.assertFalse(PerformanceHoldEntry.objects.filter(status=PerformanceHoldEntry.STATUS_HELD).exists())
        with self.assertRaises(HoldReleaseError):
            release_holds(self.employee, datetime.date(2027, 4, 1), self.hr)

    def test_api_lists_and_releases(self):
        admin = _person(is_superuser=True, is_staff=True)
        record_cycle_holds(_paid_cycle_with_hold(self.employee, self.hr))
        client = APIClient()
        client.force_authenticate(admin)
        listing = client.get('/api/payroll/performance-holds/').json()['data']
        self.assertEqual(listing['results'][0]['total_held'], '3000.00')
        response = client.post('/api/payroll/performance-holds/release/', {'employee': str(self.employee.id), 'month': '2027-03'}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        client.force_authenticate(self.employee)
        self.assertEqual(client.get('/api/payroll/performance-holds/').status_code, 403)

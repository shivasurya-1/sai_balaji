"""Loans and salary advances recovered through payroll cycles, and the HR loans API."""
import datetime
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_user
from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanType, PayrollCycle
from apps.payroll.services_loans import (
    LoanRequestError, create_loan, due_emis_for_cycle, postpone_emi, release_cycle_emis, reserve_cycle_emis, settle_cycle_emis,
)

_counter = [0]


def _person(**extra):
    _counter[0] += 1
    return make_user(f'loan.person{_counter[0]}@example.com', employee_id=f'LN{_counter[0]:04d}', **extra)


def _cycle(creator, start=datetime.date(2026, 9, 21), end=datetime.date(2026, 10, 20)):
    return PayrollCycle.objects.create(cycle_start=start, cycle_end=end, pay_date=end, created_by=creator)


class SalaryAdvanceScheduleTests(TestCase):
    def test_fixed_instalment_with_remainder_last(self):
        loan = create_loan(employee=_person(), principal=Decimal('10000'), monthly_installment=Decimal('3000'),
                           disbursement_date=datetime.date(2026, 8, 21), approved_by=None)
        amounts = list(loan.emi_schedule.order_by('installment_number').values_list('emi_amount', flat=True))
        self.assertEqual(amounts, [Decimal('3000.00'), Decimal('3000.00'), Decimal('3000.00'), Decimal('1000.00')])
        self.assertEqual(loan.tenure_months, 4)
        self.assertEqual(loan.loan_type.code, 'SALARY_ADVANCE')

    def test_limits_are_enforced(self):
        with self.assertRaises(LoanRequestError):
            create_loan(employee=_person(), principal=Decimal('100000'), monthly_installment=Decimal('1000'),
                        disbursement_date=datetime.date(2026, 8, 21), approved_by=None)   # 100 months > 60
        with self.assertRaises(LoanRequestError):
            create_loan(employee=_person(), principal=Decimal('1000'), disbursement_date=datetime.date(2026, 8, 21), approved_by=None,
                        repayment_mode=EmployeeLoan.MODE_SCHEDULE)   # a schedule loan needs months or an instalment

    def test_postponing_moves_the_amount_to_the_end(self):
        loan = create_loan(employee=_person(), principal=Decimal('6000'), monthly_installment=Decimal('2000'),
                           disbursement_date=datetime.date(2026, 8, 21), approved_by=None)
        first = loan.emi_schedule.get(installment_number=1)
        added = postpone_emi(first)
        first.refresh_from_db()
        self.assertEqual(first.status, LoanEmiSchedule.STATUS_DEFERRED)
        self.assertEqual((added.installment_number, added.emi_amount), (4, Decimal('2000.00')))
        self.assertEqual(added.due_date, datetime.date(2026, 12, 21))


class CycleRecoveryTests(TestCase):
    def setUp(self):
        self.hr = _person()
        self.employee = _person()
        self.loan = create_loan(employee=self.employee, principal=Decimal('5000'), monthly_installment=Decimal('2000'),
                                disbursement_date=datetime.date(2026, 8, 21), approved_by=self.hr)
        self.cycle = _cycle(self.hr)

    def test_only_instalments_due_by_the_cycle_end(self):
        due = due_emis_for_cycle([self.employee.id], self.cycle)
        self.assertEqual([row.installment_number for row in due[self.employee.id]], [1])   # due 21 Sep; the next on 21 Oct is too late

    def test_paid_cycle_reduces_the_balance(self):
        due = due_emis_for_cycle([self.employee.id], self.cycle)
        reserve_cycle_emis(self.cycle, [self.employee.id], due)
        self.assertEqual(settle_cycle_emis(self.cycle), 1)
        self.loan.refresh_from_db()
        self.assertEqual(self.loan.outstanding_balance, Decimal('3000.00'))
        self.assertEqual(self.loan.emi_schedule.get(installment_number=1).status, LoanEmiSchedule.STATUS_DEDUCTED)

    def test_a_reserved_instalment_is_not_taken_by_another_cycle_until_released(self):
        reserve_cycle_emis(self.cycle, [self.employee.id], due_emis_for_cycle([self.employee.id], self.cycle))
        other = _cycle(self.hr)
        self.assertEqual(due_emis_for_cycle([self.employee.id], other), {})
        release_cycle_emis(self.cycle)
        self.assertEqual(len(due_emis_for_cycle([self.employee.id], other)[self.employee.id]), 1)

    def test_reprocessing_replaces_the_reservation(self):
        due = due_emis_for_cycle([self.employee.id], self.cycle)
        reserve_cycle_emis(self.cycle, [self.employee.id], due)
        reserve_cycle_emis(self.cycle, [self.employee.id], {})   # processed again, no longer due (e.g. postponed)
        self.assertFalse(LoanEmiSchedule.objects.filter(deducted_in_cycle=self.cycle).exists())


class LoansApiTests(TestCase):
    def setUp(self):
        self.admin = _person(is_superuser=True, is_staff=True)
        self.employee = _person()
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_record_and_read_a_salary_advance(self):
        response = self.client.post('/api/payroll/loans/', {
            'employee_code': self.employee.employee_id, 'principal_amount': '12000', 'monthly_installment': '4000',
            'disbursement_date': '2026-09-01',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()['data']
        self.assertEqual(len(body['schedule']), 3)
        listing = self.client.get('/api/payroll/loans/').json()['data']
        self.assertEqual(listing['count'], 1)

    def test_an_ordinary_employee_cannot_record_loans(self):
        self.client.force_authenticate(self.employee)
        response = self.client.post('/api/payroll/loans/', {
            'employee_code': self.employee.employee_id, 'principal_amount': '12000', 'tenure_months': 3,
            'disbursement_date': '2026-09-01',
        }, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertFalse(EmployeeLoan.objects.exists())

    def test_salary_advance_type_is_listed(self):
        types = self.client.get('/api/payroll/loan-types/').json()['data']
        self.assertIn('SALARY_ADVANCE', [row['code'] for row in types])
        self.assertTrue(LoanType.objects.filter(code='SALARY_ADVANCE').exists())

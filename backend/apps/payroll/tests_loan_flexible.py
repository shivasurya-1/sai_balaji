"""Loans without a fixed EMI (client decision, 17 Dec 2026): recorded with just the amount, recovered as Admin enters it at each
payroll run, settled when the payroll is paid, and kept across a recompute."""
import datetime
from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, User
from apps.payroll.engine.legacy import LOAN_RECOVERY_LABEL, _run_payroll_processing
from apps.payroll.models import (
    EmployeeLoan, EmployeePayslip, EmployeeSalaryConfig, LoanEmiSchedule, PayrollCycle, SalaryComponent, SalaryStructure,
)
from apps.payroll.services_loan_flexible import set_cycle_recovery
from apps.payroll.services_loan_schedule import LoanRequestError
from apps.payroll.services_loan_statement import loan_totals, loan_transactions
from apps.payroll.services_loans import create_loan, release_cycle_emis, settle_cycle_emis

D = Decimal
_count = [0]


def _person(**extra):
    _count[0] += 1
    return make_user(f'flexloan{_count[0]}@example.com', employee_id=f'FL{_count[0]:04d}', **extra)


class _FlexibleCase(TestCase):
    """An employee on a 24,000 a month structure (Basic only, no PF/ESI) and a payroll computed by the engine."""

    def setUp(self):
        call_command('seed_statutory_schemes')
        call_command('seed_tax_year_config')
        self.admin = _person(is_superuser=True, is_staff=True)
        structure = SalaryStructure.objects.create(name='Flexible Loan Structure')
        SalaryComponent.objects.create(structure=structure, name='Basic', component_type=SalaryComponent.TYPE_EARNING,
                                       calculation_type=SalaryComponent.CALC_PCT_CTC, value=D('100'), order=0)
        self.employee = _person(role=make_role('flex_loan_role'), onboarding_status=User.ONBOARDING_COMPLETE,
                                date_of_joining=datetime.date(2025, 1, 1))
        EmployeeSalaryConfig.objects.create(employee=self.employee, salary_structure=structure, annual_ctc=D('288000'),
                                            effective_from=datetime.date(2025, 1, 1), pf_mode=EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE,
                                            esi_mode=EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE)
        self.cycle = PayrollCycle.objects.create(cycle_start=datetime.date(2026, 11, 21), cycle_end=datetime.date(2026, 12, 20),
                                                 pay_date=datetime.date(2026, 12, 31), created_by=self.admin)
        self.loan = create_loan(employee=self.employee, principal=D('20000'), disbursement_date=datetime.date(2026, 11, 1),
                                approved_by=self.admin, notes='Family function')
        _run_payroll_processing(self.cycle)

    def payslip(self) -> EmployeePayslip:
        return EmployeePayslip.objects.get(cycle=self.cycle, employee=self.employee)

    def refresh(self) -> EmployeeLoan:
        return EmployeeLoan.objects.get(pk=self.loan.pk)


class RecordFlexibleLoanTests(_FlexibleCase):
    def test_recorded_without_emi_or_schedule(self):
        self.assertEqual(self.loan.repayment_mode, EmployeeLoan.MODE_FLEXIBLE)
        self.assertEqual((self.loan.tenure_months, self.loan.monthly_installment), (0, None))
        self.assertFalse(self.loan.emi_schedule.exists())
        self.assertNotIn(LOAN_RECOVERY_LABEL, self.payslip().other_deductions or {})   # nothing recovered until entered
        totals = loan_totals(self.loan)
        self.assertEqual((totals['payable'], totals['left'], totals['next_due_date']), (D('20000.00'), D('20000.00'), None))

    def test_api_records_a_flexible_loan_by_default(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        response = client.post('/api/payroll/loans/', {
            'employee_code': self.employee.employee_id, 'principal_amount': '5000', 'disbursement_date': '2026-12-01'}, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()['data']
        self.assertEqual((body['repayment_mode'], body['schedule']), ('flexible', []))


class RecoverInRunTests(_FlexibleCase):
    def test_recovery_goes_on_the_payslip(self):
        net_before = self.payslip().net_pay
        set_cycle_recovery(self.loan, self.cycle, D('10000'))
        payslip = self.payslip()
        self.assertEqual(payslip.other_deductions.get(LOAN_RECOVERY_LABEL), 10000.0)
        self.assertEqual(payslip.net_pay, net_before - D('10000'))
        set_cycle_recovery(self.loan, self.cycle, D('0'))   # changed their mind: nothing this month
        self.assertEqual(self.payslip().net_pay, net_before)
        self.assertFalse(self.loan.emi_schedule.exists())

    def test_over_recovery_is_refused(self):
        with self.assertRaises(LoanRequestError):
            set_cycle_recovery(self.loan, self.cycle, D('20000.01'))          # more than the balance
        big = create_loan(employee=self.employee, principal=D('100000'), disbursement_date=datetime.date(2026, 11, 1), approved_by=self.admin)
        with self.assertRaises(LoanRequestError):
            set_cycle_recovery(big, self.cycle, D('30000'))                   # more than the net pay
        self.assertFalse(LoanEmiSchedule.objects.filter(loan=big).exists())

    def test_balance_goes_down_only_when_the_payroll_is_paid(self):
        set_cycle_recovery(self.loan, self.cycle, D('5000'))
        self.assertEqual(self.refresh().outstanding_balance, D('20000.00'))
        self.assertEqual(settle_cycle_emis(self.cycle), 1)
        loan = self.refresh()
        self.assertEqual(loan.outstanding_balance, D('15000.00'))
        totals = loan_totals(loan)
        self.assertEqual((totals['paid'], totals['left']), (D('5000.00'), D('15000.00')))
        entry = loan_transactions(loan)[-1]
        self.assertEqual((entry['title'], entry['paid'], entry['balance']), ('Recovered in payroll, Dec 2026 pay', D('5000.00'), D('15000.00')))

    def test_recompute_keeps_the_recovery(self):
        set_cycle_recovery(self.loan, self.cycle, D('2000'))
        net = self.payslip().net_pay
        _run_payroll_processing(self.cycle)
        _run_payroll_processing(self.cycle)
        self.assertEqual(self.payslip().other_deductions.get(LOAN_RECOVERY_LABEL), 2000.0)
        self.assertEqual(self.payslip().net_pay, net)
        self.assertEqual(LoanEmiSchedule.objects.filter(loan=self.loan, deducted_in_cycle=self.cycle).count(), 1)

    def test_not_carried_to_another_payroll(self):
        set_cycle_recovery(self.loan, self.cycle, D('2000'))
        release_cycle_emis(self.cycle)                                    # the payroll was cancelled
        self.assertFalse(self.loan.emi_schedule.exists())
        self.assertEqual(self.refresh().outstanding_balance, D('20000.00'))

    def test_released_payslips_are_locked(self):
        PayrollCycle.objects.filter(pk=self.cycle.pk).update(status=PayrollCycle.STATUS_QUERY_WINDOW_OPEN)
        with self.assertRaises(LoanRequestError):
            set_cycle_recovery(self.loan, self.cycle, D('1000'))


class CycleRecoveryApiTests(_FlexibleCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.url = f'/api/payroll/cycles/{self.cycle.id}/flexible-loan-recoveries/'

    def test_list_enter_and_audit(self):
        rows = self.client.get(self.url).json()['data']['rows']
        self.assertEqual([(row['loan'], row['outstanding_balance'], row['amount']) for row in rows],
                         [(str(self.loan.id), '20000.00', '0.00')])
        response = self.client.post(self.url, {'loan': str(self.loan.id), 'amount': '7500'}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['data']['rows'][0]['amount'], '7500.00')
        log = AuditLog.objects.get(action='loan_recovery_entered', object_id=str(self.loan.id))
        self.assertEqual((log.changes['from'], log.changes['to'], log.changes['pay_month']), ('0.00', '7500.00', 'Dec 2026'))

    def test_over_recovery_refused_by_the_api(self):
        response = self.client.post(self.url, {'loan': str(self.loan.id), 'amount': '25000'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('more than the balance', response.json()['message'])

    def test_payroll_rights_alone_cannot_enter(self):
        self.client.force_authenticate(self.employee)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, {'loan': str(self.loan.id), 'amount': '100'}, format='json').status_code, 403)

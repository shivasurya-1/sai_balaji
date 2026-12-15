"""A running loan: interest agreed per loan, changing a month's amount, missed months, repayments outside payroll, closing,
cancelling a wrong entry, the payslip of a calculated payroll, and the papers."""
import datetime
import io
from decimal import Decimal
from unittest.mock import patch

import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import Position
from apps.payroll.engine.legacy import LOAN_RECOVERY_LABEL
from apps.payroll.models import EmployeeLoan, EmployeePayslip, LoanEmiSchedule, LoanType, PayrollCycle
from apps.payroll.services_loan_changes import change_instalment, payoff, record_payment, void_payment
from apps.payroll.services_loan_statement import loan_totals, loan_transactions
from apps.payroll.services_loans import (
    LoanRequestError, create_loan, due_emis_for_cycle, reserve_cycle_emis, settle_cycle_emis,
)
from core.access import SCOPE_COMPANY, current_seat
from core.storage import ImageKitStorage

_count = [0]
D = Decimal


def _person(**extra):
    _count[0] += 1
    return make_user(f'loanchange{_count[0]}@example.com', employee_id=f'LC{_count[0]:04d}', **extra)


def _months_ago(months, day=1):
    today = timezone.localdate()
    index = today.year * 12 + today.month - 1 - months
    return datetime.date(index // 12, index % 12 + 1, day)


def _proof(name='receipt.png'):
    return SimpleUploadedFile(name, b'\x89PNG\r\n\x1a\n' + b'0' * 64, content_type='image/png')


class _LoanCase(TestCase):
    def setUp(self):
        for method, stand_in in (('_save', lambda storage, name, content: name.replace('\\', '/')), ('delete', lambda storage, name: None)):
            patcher = patch.object(ImageKitStorage, method, stand_in)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.hr, self.employee = _person(is_superuser=True), _person()

    def loan(self, amount='12000', **terms):
        terms.setdefault('disbursement_date', _months_ago(0))
        if 'tenure_months' not in terms:
            terms.setdefault('monthly_installment', D('3000'))
        return create_loan(employee=self.employee, principal=D(amount), approved_by=self.hr, **terms)

    def amounts(self, loan, status='pending'):
        return [str(row.emi_amount) for row in loan.emi_schedule.filter(status=status).order_by('due_date', 'installment_number')]

    def cycle(self, loan, *, status=PayrollCycle.STATUS_PAYSLIPS_GENERATED, net='20000'):
        """A calculated payroll carrying the loan's next instalment, with the employee's payslip."""
        row = loan.emi_schedule.filter(status='pending').order_by('due_date').first()
        cycle = PayrollCycle.objects.create(cycle_start=row.due_date - datetime.timedelta(days=20), cycle_end=row.due_date,
                                            pay_date=row.due_date, created_by=self.hr, status=status)
        reserve_cycle_emis(cycle, [self.employee.id], due_emis_for_cycle([self.employee.id], cycle))
        payslip = EmployeePayslip.objects.create(
            cycle=cycle, employee=self.employee, annual_ctc=D('300000'), monthly_ctc=D('25000'), gross_earnings=D(net) + row.emi_amount,
            other_deductions={LOAN_RECOVERY_LABEL: float(row.emi_amount)}, total_deductions=row.emi_amount, net_pay=D(net))
        row.refresh_from_db()
        return cycle, row, payslip

    def pay(self, loan, amount, **extra):
        return record_payment(loan, **{'amount': D(amount), 'paid_on': timezone.localdate(), 'method': 'cash', 'proof': _proof(),
                                       'actor': self.hr, **extra})


class InterestTermsTests(_LoanCase):
    def test_fixed_amount_with_flat_interest(self):
        # 12% a year on 12,000 is 120 a month: 2,000 a month pays 1,880 of the principal, so 7 months.
        loan = self.loan(interest_type='simple', interest_rate=D('12'), monthly_installment=D('2000'))
        rows = list(loan.emi_schedule.order_by('installment_number'))
        self.assertEqual((loan.tenure_months, loan.total_interest), (7, D('840.00')))
        self.assertEqual((rows[0].principal_component, rows[0].interest_component), (D('1880.00'), D('120.00')))
        self.assertEqual(sum(row.principal_component for row in rows), D('12000.00'))
        self.assertEqual(sum(row.interest_component for row in rows), D('840.00'))

    def test_fixed_amount_with_reducing_interest(self):
        loan = self.loan(interest_type='reducing', interest_rate=D('12'), monthly_installment=D('4000'))
        rows = list(loan.emi_schedule.order_by('installment_number'))
        self.assertEqual([row.interest_component for row in rows[:2]], [D('120.00'), D('81.20')])
        self.assertEqual(sum(row.principal_component for row in rows), D('12000.00'))
        self.assertTrue(all(row.emi_amount == D('4000') for row in rows[:-1]))

    def test_amount_that_only_covers_interest_is_refused(self):
        for kind in ('simple', 'reducing'):
            with self.assertRaises(LoanRequestError):
                self.loan(interest_type=kind, interest_rate=D('12'), monthly_installment=D('120'))

    def test_changing_the_loan_type_later_does_not_change_the_loan(self):
        kind = LoanType.objects.create(code='PERSONAL_T', name='Personal', interest_type='reducing', interest_rate=D('10'))
        loan = self.loan(loan_type=kind, tenure_months=6)
        LoanType.objects.filter(pk=kind.pk).update(interest_rate=D('24'))
        self.assertEqual(EmployeeLoan.objects.get(pk=loan.pk).interest, ('reducing', D('10.00')))

    def test_recovery_can_start_in_the_month_agreed(self):
        start = _months_ago(0, day=20)
        self.assertEqual(self.loan(first_due_date=start).emi_schedule.order_by('due_date').first().due_date, start)

    def test_nobody_records_their_own_loan(self):
        with self.assertRaises(LoanRequestError):
            create_loan(employee=self.hr, principal=D('1000'), monthly_installment=D('500'), disbursement_date=_months_ago(0), approved_by=self.hr)


class ChangeAmountTests(_LoanCase):
    def first(self, loan):
        return loan.emi_schedule.order_by('installment_number').first()

    def test_less_this_month_moves_the_rest_to_the_end(self):
        loan = self.loan()
        change_instalment(self.first(loan), D('1000'), reason='Medical')
        self.assertEqual(self.amounts(loan), ['1000.00', '3000.00', '3000.00', '3000.00', '2000.00'])

    def test_more_this_month_ends_sooner(self):
        loan = self.loan()
        change_instalment(self.first(loan), D('6000'), reason='Bonus')
        self.assertEqual(self.amounts(loan), ['6000.00', '3000.00', '3000.00'])

    def test_new_amount_from_now_on(self):
        loan = self.loan()
        change_instalment(self.first(loan), D('2000'), reason='Agreed', from_now_on=True)
        self.assertEqual(self.amounts(loan), ['2000.00'] * 6)
        loan.refresh_from_db()
        self.assertEqual(loan.monthly_installment, D('2000.00'))

    def test_not_paid_this_month_is_noted_and_can_be_put_back(self):
        loan = self.loan(disbursement_date=_months_ago(0))
        row = change_instalment(self.first(loan), D('0'), reason='On unpaid leave')
        self.assertEqual((row.status, self.amounts(loan)), ('skipped', ['3000.00'] * 4))
        missed = [entry for entry in loan_transactions(EmployeeLoan.objects.get(pk=loan.pk)) if entry['kind'] == 'missed']
        self.assertEqual((len(missed), missed[0]['detail']), (1, '3000.00 was due: On unpaid leave'))
        change_instalment(row, D('3000'), reason='Paid after all')
        self.assertEqual(self.amounts(loan), ['3000.00'] * 4)

    def test_missed_month_keeps_its_interest_on_a_reducing_loan(self):
        loan = self.loan(interest_type='reducing', interest_rate=D('12'), monthly_installment=D('4000'))
        change_instalment(self.first(loan), D('0'), reason='No salary')
        second = loan.emi_schedule.filter(status='pending').order_by('due_date').first()
        self.assertEqual(second.interest_component, D('240.00'))   # the missed month's 120 and this month's 120
        self.assertEqual(sum(loan.emi_schedule.filter(status='pending').values_list('principal_component', flat=True)), D('12000.00'))

    def test_flat_interest_total_never_changes(self):
        loan = self.loan(interest_type='simple', interest_rate=D('12'), monthly_installment=D('2000'))
        change_instalment(self.first(loan), D('0'), reason='No salary')
        change_instalment(loan.emi_schedule.filter(status='pending').order_by('due_date').first(), D('5000'), reason='Bonus', from_now_on=True)
        waiting = loan.emi_schedule.filter(status='pending')
        self.assertEqual(sum(waiting.values_list('interest_component', flat=True)), D('840.00'))
        self.assertEqual(sum(waiting.values_list('principal_component', flat=True)), D('12000.00'))

    def test_limits(self):
        loan = self.loan()
        for amount in ('12001', '-1', '3000'):   # more than the balance, negative, unchanged
            with self.assertRaises(LoanRequestError):
                change_instalment(self.first(loan), D(amount))


class CalculatedPayrollTests(_LoanCase):
    def test_change_updates_the_payslip_until_it_is_released(self):
        loan = self.loan()
        cycle, row, payslip = self.cycle(loan)
        change_instalment(row, D('1000'), reason='Asked for less')
        payslip.refresh_from_db()
        self.assertEqual((payslip.net_pay, payslip.total_deductions, payslip.other_deductions), (D('22000.00'), D('1000.00'), {LOAN_RECOVERY_LABEL: 1000.0}))
        row.refresh_from_db()
        change_instalment(row, D('0'), reason='Not this month')
        payslip.refresh_from_db()
        self.assertEqual((payslip.net_pay, payslip.other_deductions), (D('23000.00'), {}))
        change_instalment(row, D('3000'), reason='Back to normal')
        payslip.refresh_from_db()
        self.assertEqual(payslip.net_pay, D('20000.00'))
        PayrollCycle.objects.filter(pk=cycle.pk).update(status=PayrollCycle.STATUS_QUERY_WINDOW_OPEN)
        with self.assertRaises(LoanRequestError):
            change_instalment(row, D('500'), reason='Too late')

    def test_cannot_take_more_than_the_pay(self):
        _cycle, row, _payslip = self.cycle(self.loan('50000', monthly_installment=D('3000')), net='5000')
        with self.assertRaises(LoanRequestError):
            change_instalment(row, D('9000'), reason='Faster')

    def test_paid_payroll_takes_the_changed_amount_off_the_balance(self):
        loan = self.loan()
        cycle, row, _payslip = self.cycle(loan)
        change_instalment(row, D('5000'), reason='Bonus month')
        settle_cycle_emis(cycle)
        loan = EmployeeLoan.objects.get(pk=loan.pk)
        totals = loan_totals(loan)
        self.assertEqual((loan.outstanding_balance, totals['paid'], totals['left'], totals['payable']), (D('7000.00'), D('5000.00'), D('7000.00'), D('12000.00')))

    def test_closing_takes_the_instalment_off_the_payroll(self):
        loan = self.loan()
        cycle, _row, payslip = self.cycle(loan)
        self.pay(loan, '12000', closes_loan=True)
        payslip.refresh_from_db()
        self.assertEqual(payslip.net_pay, D('23000.00'))
        self.assertEqual(settle_cycle_emis(cycle), 0)


class RepaymentTests(_LoanCase):
    def test_part_payment_lowers_the_balance_and_shortens_the_loan(self):
        loan = self.loan()
        self.pay(loan, '5000', method='upi', reference_number='UPI123')
        loan.refresh_from_db()
        self.assertEqual((loan.outstanding_balance, self.amounts(loan)), (D('7000.00'), ['3000.00', '3000.00', '1000.00']))

    def test_proof_is_optional_but_the_same_payment_cannot_be_entered_twice(self):
        loan = self.loan()
        payment = self.pay(loan, '1000', proof=None, method='upi', reference_number='UPI55')
        self.assertFalse(payment.proof)
        with self.assertRaises(LoanRequestError):
            self.pay(loan, '1000', proof=None, method='upi', reference_number='upi55')
        void_payment(payment, reason='Wrong amount', actor=self.hr)
        self.pay(loan, '1500', proof=None, method='upi', reference_number='UPI55')

    def test_wrong_proof_reference_and_date_are_refused(self):
        loan = self.loan()
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        bad_file = SimpleUploadedFile('a.png', b'not an image', content_type='image/png')
        for wrong in ({'proof': bad_file}, {'method': 'upi'}, {'method': 'gold'}, {'paid_on': tomorrow}):
            with self.assertRaises(LoanRequestError):
                self.pay(loan, '1000', **wrong)
        self.assertFalse(loan.payments.exists())

    def test_closing_needs_the_exact_amount(self):
        loan = self.loan()
        with self.assertRaises(LoanRequestError):
            self.pay(loan, '11999', closes_loan=True)
        with self.assertRaises(LoanRequestError):
            self.pay(loan, '12000')   # the whole balance as a part payment
        self.pay(loan, '12000', closes_loan=True)
        loan.refresh_from_db()
        self.assertEqual((loan.status, loan.outstanding_balance, loan.closed_on), ('closed', D('0.00'), timezone.localdate()))
        self.assertEqual(self.amounts(loan), [])

    def test_interest_can_be_waived_on_closing(self):
        loan = self.loan(interest_type='simple', interest_rate=D('12'), monthly_installment=D('2000'))
        self.assertEqual(payoff(loan, timezone.localdate())['total'], D('12840.00'))
        payment = self.pay(loan, '12000', closes_loan=True, waive_interest=True)
        self.assertEqual((payment.interest_waived, payment.interest_component), (D('840.00'), D('0.00')))

    def test_interest_is_only_taken_for_months_that_are_over(self):
        terms = {'interest_type': 'reducing', 'interest_rate': D('12'), 'monthly_installment': D('4000')}
        # A month still to come is already marked as not paid: today's payment is all principal.
        coming = self.loan(disbursement_date=timezone.localdate(), **terms)
        change_instalment(coming.emi_schedule.first(), D('0'), reason='Leave')
        self.assertEqual(payoff(coming, timezone.localdate())['interest'], D('0.00'))
        self.assertEqual(self.pay(coming, '5000').interest_component, D('0.00'))
        # A month that is over and was not paid: its 120 is taken first.
        gone = self.loan(disbursement_date=timezone.localdate() - datetime.timedelta(days=40), **terms)
        LoanEmiSchedule.objects.filter(pk=gone.emi_schedule.first().pk).update(status='skipped', change_note='No salary')
        self.assertEqual(self.pay(gone, '5000').interest_component, D('120.00'))

    def test_cancelling_the_closing_payment_opens_the_loan_again(self):
        loan = self.loan(disbursement_date=_months_ago(8))
        payment = self.pay(loan, '12000', closes_loan=True)
        void_payment(payment, reason='Cheque bounced', actor=self.hr)
        loan.refresh_from_db()
        self.assertEqual((loan.status, loan.outstanding_balance, self.amounts(loan)), ('active', D('12000.00'), ['3000.00'] * 4))
        # Months gone by while it was closed are not all deducted at once.
        self.assertGreaterEqual(loan.emi_schedule.order_by('due_date').first().due_date, timezone.localdate())
        kinds = [entry['kind'] for entry in loan_transactions(EmployeeLoan.objects.get(pk=loan.pk))]
        self.assertEqual(kinds, ['given', 'voided'])
        with self.assertRaises(LoanRequestError):
            void_payment(payment, reason='Again', actor=self.hr)


class LoanActionsApiTests(_LoanCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.client.force_authenticate(self.hr)

    def test_the_whole_life_of_a_loan(self):
        created = self.client.post('/api/payroll/loans/', {
            'employee_code': self.employee.employee_id, 'principal_amount': '10000', 'monthly_installment': '2500', 'interest_type': 'none',
            'disbursement_date': _months_ago(0).isoformat()}, format='json')
        self.assertEqual(created.status_code, 201, created.content)
        loan_id, first = created.json()['data']['id'], created.json()['data']['schedule'][0]
        base = f'/api/payroll/loans/{loan_id}'
        changed = self.client.post(f"/api/payroll/loans/emis/{first['id']}/amount/", {'amount': '0', 'reason': 'No pay'}, format='json')
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(changed.json()['data']['totals']['months_missed'], 1)
        paid = self.client.post(f'{base}/payments/', {'amount': '4000', 'paid_on': timezone.localdate().isoformat(), 'method': 'cash', 'proof': _proof()}, format='multipart')
        self.assertEqual(paid.status_code, 201, paid.content)
        self.assertEqual(paid.json()['data']['totals']['left'], '6000.00')
        self.assertEqual(self.client.get(f'{base}/documents/closure/').status_code, 400)
        due = self.client.get(f'{base}/payoff/').json()['data']['total']
        closed = self.client.post(f'{base}/payments/', {'amount': due, 'paid_on': timezone.localdate().isoformat(), 'method': 'bank_transfer',
                                                        'reference_number': 'NEFT1', 'closes_loan': 'true', 'proof': _proof()}, format='multipart')
        self.assertEqual(closed.json()['data']['status'], 'closed', closed.content)
        history = self.client.get(f'{base}/transactions/').json()['data']
        self.assertEqual({entry['kind'] for entry in history}, {'given', 'missed', 'payment'})
        for kind in ('agreement', 'closure', 'statement'):
            paper = self.client.get(f'{base}/documents/{kind}/')
            self.assertEqual((paper.status_code, paper.content[:4]), (200, b'%PDF'), kind)
        book = openpyxl.load_workbook(io.BytesIO(self.client.get('/api/payroll/loans/export/').content))
        self.assertEqual(book.sheetnames, ['Loans', 'Transactions'])
        self.assertEqual(self.client.get(f'{base}/logs/').json()['data'][0]['action'], 'loan_closed')

    def test_preview_matches_what_is_saved_and_saves_nothing(self):
        loan = self.loan(interest_type='reducing', interest_rate=D('12'))
        emi = loan.emi_schedule.first()
        url, before = f'/api/payroll/loans/emis/{emi.id}/amount/', self.amounts(loan)
        for change in ({'amount': '1000'}, {'amount': '2000', 'from_now_on': True}, {'amount': '0'}):
            shown = self.client.get(f'{url}preview/', change).json()['data']
            self.assertEqual(self.amounts(loan), before)
            self.assertEqual((shown['before']['months_left'], shown['after']['months_left']), (len(before), len(shown['plan'])))
            self.assertEqual(shown['plan'][-1]['left_after'], '0.00')
        self.client.post(url, {'amount': '0'}, format='json')   # no reason needed
        self.assertEqual(self.amounts(loan), [row['amount'] for row in shown['plan']])
        self.assertEqual(loan_totals(EmployeeLoan.objects.get(pk=loan.pk))['months_missed'], 1)

    def test_preview_warns_about_too_much_money(self):
        loan = self.loan()
        too_much = self.client.get(f'/api/payroll/loans/emis/{loan.emi_schedule.first().id}/amount/preview/', {'amount': '12500'})
        self.assertIn('more than the balance', too_much.json()['message'])
        today = timezone.localdate().isoformat()
        over = self.client.get(f'/api/payroll/loans/{loan.id}/payments/preview/', {'amount': '12000.01', 'paid_on': today})
        self.assertIn('₹12,000.00 settles the loan', over.json()['message'])
        part = self.client.get(f'/api/payroll/loans/{loan.id}/payments/preview/', {'amount': '3500', 'paid_on': today}).json()['data']
        self.assertEqual((part['before']['left'], part['after']['left'], part['after']['months_left']), ('12000.00', '8500.00', 3))
        self.assertFalse(loan.payments.exists())

    def test_payroll_shows_its_loan_deductions(self):
        cycle, row, _payslip = self.cycle(self.loan())
        data = self.client.get(f'/api/payroll/cycles/{cycle.id}/loan-recoveries/').json()['data']
        self.assertEqual((data['lock_reason'], data['rows'][0]['id'], data['rows'][0]['net_pay']), ('', str(row.id), '20000.00'))

    def test_the_employee_sees_only_their_own_recorded_loan(self):
        self.client.force_authenticate(self.employee)
        mine = '/api/payroll/my-loans/'
        self.assertEqual(self.client.get(mine).json()['data'], [])   # nothing before HR records it
        self.client.force_authenticate(self.hr)
        created = self.client.post('/api/payroll/loans/', {'employee_code': self.employee.employee_id, 'principal_amount': '9000', 'monthly_installment': '3000',
                                                          'disbursement_date': _months_ago(0).isoformat()}, format='json')
        loan = EmployeeLoan.objects.get(pk=created.json()['data']['id'])
        self.pay(loan, '2000')
        self.client.force_authenticate(self.employee)
        seen = self.client.get(mine).json()['data'][0]
        self.assertEqual((seen['totals']['paid'], seen['totals']['left'], [t['kind'] for t in seen['transactions']]), ('2000.00', '7000.00', ['given', 'payment']))
        self.assertEqual(self.client.get(f'{mine}{loan.id}/statement/').content[:4], b'%PDF')
        self.client.force_authenticate(_person())
        self.assertEqual(self.client.get(mine).json()['data'], [])
        self.assertEqual(self.client.get(f'{mine}{loan.id}/statement/').status_code, 404)

    def test_employees_cannot_ask_for_a_loan_in_the_app(self):
        self.client.force_authenticate(self.employee)
        asked = self.client.post('/api/payroll/my-loan-requests/', {'amount': '5000', 'reason': 'Trip'}, format='json')
        self.assertEqual(asked.status_code, 404)
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.client.get('/api/payroll/loan-requests/').status_code, 404)

    def test_loans_are_for_admin_only(self):
        loan = self.loan()
        payroll = ['payroll.view', 'payroll.create', 'payroll.edit', 'payroll.export']
        head_office_hr = _person(role=make_role('loan_ho_hr', permission_codenames=payroll))
        admin = _person(role=make_role('loan_admin', permission_codenames=[*payroll, 'settings.edit']))
        Position.objects.filter(pk=current_seat(head_office_hr).pk).update(data_scope=SCOPE_COMPANY)
        paths = ['loans/', 'loans/summary/', 'loans/logs/', 'loans/export/', 'loan-types/', f'loans/{loan.id}/', f'loans/{loan.id}/logs/',
                 f'loans/{loan.id}/transactions/', f'loans/{loan.id}/documents/statement/', f'loans/{loan.id}/payoff/']
        for person, allowed in ((head_office_hr, False), (admin, True)):
            self.client.force_authenticate(person)
            for path in paths:
                with self.subTest(path=path, admin=allowed):
                    status = self.client.get(f'/api/payroll/{path}').status_code
                    self.assertEqual(status, 200) if allowed else self.assertIn(status, (403, 404))
        self.client.force_authenticate(head_office_hr)
        for path in ('loans/', 'loan-types/', f'loans/{loan.id}/foreclose/', f'loans/{loan.id}/payments/'):
            self.assertIn(self.client.post(f'/api/payroll/{path}', {}, format='json').status_code, (403, 404), path)

    def test_who_may_do_what(self):
        loan = self.loan()
        emi = LoanEmiSchedule.objects.filter(loan=loan).first()
        change = f'/api/payroll/loans/emis/{emi.id}/amount/'
        for person in (self.employee, _person(role=make_role('loan_reader', permission_codenames=['payroll.view']))):
            self.client.force_authenticate(person)
            self.assertIn(self.client.post(change, {'amount': '1', 'reason': 'x'}, format='json').status_code, (403, 404))
        self.client.force_authenticate(self.employee)
        for path in ('transactions/', 'documents/statement/', 'payoff/'):
            self.assertIn(self.client.get(f'/api/payroll/loans/{loan.id}/{path}').status_code, (403, 404))
        EmployeeLoan.objects.filter(pk=loan.pk).update(employee=self.hr)
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.client.post(change, {'amount': '1', 'reason': 'x'}, format='json').status_code, 403)   # own loan

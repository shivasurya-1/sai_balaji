"""
Phase 4: pay outcomes of a review. Admin's pay change / promotion is raised as a Personnel Action (Admin is the maker; a second
person approves on its route), and when it is applied the arrears for months already paid are booked as a payroll adjustment.

Arrears figures are worked by hand from the test structure (Basic 40% of CTC, HRA 50% of Basic, Special allowance = the rest,
so monthly gross = monthly CTC): 12,00,000 a year pays 1,00,000 a month; 15,60,000 pays 1,30,000.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.test import TestCase

from apps.accounts.factories import make_role, make_user
from apps.accounts.models_personnel_action import PersonnelActionRequest as PAR
from apps.accounts.services_personnel_actions import ActionRequestError, decide
from apps.payroll.models import (
    EmployeePayslip, EmployeeSalaryConfig, PayrollAdjustment, PayrollCycle, SalaryComponent, SalaryStructure,
)
from apps.payroll.services_revision_arrears import revision_arrears
from apps.performance.models_cases import CASE_PROBATION, CASE_PROMOTION, CASE_SALARY_CORRECTION, CaseEvent
from apps.performance.services_cases import CaseError, decide_case, open_case

BRANCH = 'Pay Test Branch'
TODAY = date(2026, 12, 3)


def _structure() -> SalaryStructure:
    structure = SalaryStructure.objects.create(name='Review pay test', is_default=True)
    for order, (name, kind, value) in enumerate([
        ('Basic', SalaryComponent.CALC_PCT_CTC, Decimal('40')), ('HRA', SalaryComponent.CALC_PCT_BASIC, Decimal('50')),
        ('Special Allowance', SalaryComponent.CALC_BALANCE_CTC, Decimal('0')),
    ]):
        SalaryComponent.objects.create(structure=structure, name=name, component_type=SalaryComponent.TYPE_EARNING,
                                       calculation_type=kind, value=value, order=order)
    return structure


def _released_month(employee, structure, start: date, end: date, *, gross='100000', lop_days='0', lop='0', status='paid'):
    cycle = PayrollCycle.objects.create(cycle_start=start, cycle_end=end, pay_date=end, created_by=employee)
    return EmployeePayslip.objects.create(
        cycle=cycle, employee=employee, salary_structure=structure, annual_ctc=Decimal('1200000'), monthly_ctc=Decimal('100000'),
        basic=Decimal('40000'), hra=Decimal('20000'), special_allowance=Decimal('40000'), gross_earnings=Decimal(gross),
        total_working_days=26, lop_days=Decimal(lop_days), lop_deduction=Decimal(lop), net_pay=Decimal(gross) - Decimal(lop),
        status=status,
    )


class PayFixture(TestCase):
    def setUp(self):
        admin_role = make_role('rv_pay_admin', permission_codenames=['performance.admin', 'employees.raise_action',
                                                                    'employees.view', 'payroll.view'])
        hr_role = make_role('rv_pay_hr', permission_codenames=['employees.view', 'employees.edit', 'employees.approve'])
        payroll_role = make_role('rv_pay_payroll', permission_codenames=['employees.view', 'payroll.view', 'payroll.edit'])
        self.admin = make_user('rv.admin@example.com', role=admin_role, full_name='Asha Admin', employee_id='RA1', branch=BRANCH)
        self.hr = make_user('rv.hr@example.com', role=hr_role, full_name='Hari HR', employee_id='RH1', branch=BRANCH)
        self.payroll = make_user('rv.pay@example.com', role=payroll_role, full_name='Pavan Payroll', employee_id='RP1', branch=BRANCH)
        self.employee = make_user('rv.emp@example.com', full_name='Ravi Teja', employee_id='RE1', branch=BRANCH)
        self.structure = _structure()
        EmployeeSalaryConfig.objects.create(employee=self.employee, annual_ctc=Decimal('1200000'), salary_structure=self.structure,
                                            effective_from=date(2025, 4, 1), is_active=True)
        _released_month(self.employee, self.structure, date(2026, 9, 1), date(2026, 9, 30))
        _released_month(self.employee, self.structure, date(2026, 10, 1), date(2026, 10, 31))


class ArrearsCalculationTests(PayFixture):
    def test_full_months_pay_the_monthly_difference(self):
        preview = revision_arrears(self.employee, Decimal('1560000'), date(2026, 9, 1), today=TODAY)
        self.assertEqual([row['difference'] for row in preview['months']], ['30000.00', '30000.00'])
        self.assertEqual(preview['total'], '60000.00')
        self.assertEqual(preview['pay_month'], '2026-11-01')  # the month after the last one paid

    def test_loss_of_pay_days_are_kept_at_the_new_rate(self):
        # November: 2 LOP days of 26 → paid 1,00,000 - 7,692.31; at the new rate 1,30,000 - 10,000 = 1,20,000.
        _released_month(self.employee, self.structure, date(2026, 11, 1), date(2026, 11, 30), lop_days='2', lop='7692.31')
        preview = revision_arrears(self.employee, Decimal('1560000'), date(2026, 11, 1), today=TODAY)
        self.assertEqual(preview['months'][0]['difference'], '27692.31')
        self.assertEqual(preview['pay_month'], '2026-12-01')

    def test_mid_month_start_pays_only_the_days_from_the_effective_date(self):
        # From 16 Oct: 16 of October's 31 days, September is before the date.
        preview = revision_arrears(self.employee, Decimal('1560000'), date(2026, 10, 16), today=TODAY)
        self.assertEqual(len(preview['months']), 1)
        self.assertEqual(preview['months'][0]['difference'], str((Decimal('30000') * 16 / 31).quantize(Decimal('0.01'))))

    def test_a_month_not_yet_released_is_left_to_payroll(self):
        _released_month(self.employee, self.structure, date(2026, 11, 1), date(2026, 11, 30), status='draft')
        preview = revision_arrears(self.employee, Decimal('1560000'), date(2026, 9, 1), today=TODAY)
        self.assertEqual(len(preview['months']), 2)

    def test_a_lower_ctc_gives_a_recovery(self):
        preview = revision_arrears(self.employee, Decimal('1080000'), date(2026, 10, 1), today=TODAY)
        self.assertEqual(preview['total'], '-10000.00')


class PayDecisionTests(PayFixture):
    def _decide(self, case_type=CASE_SALARY_CORRECTION, outcome='pay_change', **payload):
        case = open_case(employee=self.employee, actor=self.admin, case_type=case_type)
        body = {'annual_ctc': '1560000', 'reason': 'correction', **payload}
        decide_case(case, actor=self.admin, rating=None, note='Pay was set wrong at joining.', effective_date=date(2026, 9, 1),
                    outcome=outcome, payload=body)
        case.refresh_from_db()
        return case

    def test_the_decision_raises_a_pay_change_for_a_second_person_and_changes_nothing_yet(self):
        case = self._decide()
        action = PAR.objects.get(pk=case.decision.payload['action_request_id'])
        self.assertEqual((action.action_type, action.status, action.raised_by_id), (PAR.TYPE_PAY_CHANGE, PAR.STATUS_PENDING, self.admin.pk))
        self.assertEqual(action.payload['annual_ctc'], '1560000')
        self.assertEqual(EmployeeSalaryConfig.objects.get(employee=self.employee, is_active=True).annual_ctc, Decimal('1200000'))
        self.assertEqual(case.decision.payload['arrears_preview']['total'], '60000.00')
        with self.assertRaises(ActionRequestError):  # the maker can never be a checker
            decide(action.pk, self.admin, 'approve')

    def test_once_approved_and_applied_the_arrears_are_booked_in_payroll(self):
        case = self._decide()
        action_id = case.decision.payload['action_request_id']
        decide(action_id, self.hr, 'approve')
        decide(action_id, self.payroll, 'approve')
        self.assertEqual(EmployeeSalaryConfig.objects.get(employee=self.employee, is_active=True).annual_ctc, Decimal('1560000'))
        adjustment = PayrollAdjustment.objects.get(employee=self.employee)
        self.assertEqual((adjustment.type, adjustment.amount), (PayrollAdjustment.ARREAR, Decimal('60000.00')))
        self.assertIsNone(adjustment.created_by)   # booked by the system: the approvers agreed the CTC, not this amount
        case.decision.refresh_from_db()
        self.assertEqual(case.decision.payload['arrears_adjustment_id'], str(adjustment.pk))
        self.assertTrue(CaseEvent.objects.filter(case=case, kind='applied').exists())
        self.assertEqual(PayrollAdjustment.objects.filter(employee=self.employee).count(), 1)

    def test_a_rejected_change_is_reported_on_the_review_and_books_nothing(self):
        case = self._decide()
        decide(case.decision.payload['action_request_id'], self.hr, 'reject', note='Check the offer letter first.')
        event = CaseEvent.objects.get(case=case, kind='not_applied')
        self.assertIn('Check the offer letter first.', event.text)
        self.assertFalse(PayrollAdjustment.objects.filter(employee=self.employee).exists())

    def test_the_same_ctc_or_a_missing_reason_is_refused(self):
        with self.assertRaises(CaseError):
            self._decide(annual_ctc='1200000')
        with self.assertRaises(CaseError):
            self._decide(reason='initial')

    def test_no_change_closes_a_correction_without_raising_anything(self):
        case = open_case(employee=self.employee, actor=self.admin, case_type=CASE_SALARY_CORRECTION)
        decide_case(case, actor=self.admin, rating=None, note='Pay is right.', outcome='no_change')
        self.assertFalse(PAR.objects.filter(employee=self.employee).exists())

    def test_a_promotion_needs_a_position_and_pay_outcomes_do_not_fit_probation(self):
        with self.assertRaises(CaseError):
            self._decide(case_type=CASE_PROMOTION, outcome='promote', reason='performance_based')
        case = open_case(employee=self.employee, actor=self.admin, case_type=CASE_PROBATION)
        with self.assertRaises(CaseError):
            decide_case(case, actor=self.admin, rating=None, note='x', outcome='pay_change', payload={'annual_ctc': '1'})

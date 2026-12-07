"""
Phases 5-10: settings, company cycles (scope rules, launch, pause / stop / close), sharing results with the employee,
the employee's view (never anyone's input), PDFs and reminders.
"""
from __future__ import annotations

from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import User
from apps.notifications.models import Notification
from apps.performance.models_cases import CASE_CLOSED, CASE_CYCLE, ReviewCase
from apps.performance.models_cycles import CYCLE_LIVE, CYCLE_PAUSED, CaseCycle, CycleScopeRule, ReviewSettings
from apps.performance.services_case_cycles import launch, participants, set_status
from apps.performance.services_case_inputs import submit
from apps.performance.services_case_pdf import review_pdf
from apps.performance.services_case_probation import alert_days
from apps.performance.services_case_reminders import run_reminders
from apps.performance.services_case_results import share_result
from apps.performance.services_cases import CaseError, decide_case
from apps.performance.tests_cases import CaseFixture

ADMIN = make_role('cycle_admin', permission_codenames=['performance.admin', 'employees.view'], data_scope='company')


def _api(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


class CycleFixture(TestCase):
    def setUp(self):
        self.admin = make_user('cy.admin@example.com', role=ADMIN, full_name='Asha Admin', employee_id='CY-A', branch='Hyderabad')
        self.lead = make_user('cy.lead@example.com', full_name='Lata Lead', employee_id='CY-L', branch='Bengaluru')
        self.b1 = make_user('cy.b1@example.com', full_name='Bala One', employee_id='CY-1', branch='Bengaluru', reporting_manager=self.lead)
        self.b2 = make_user('cy.b2@example.com', full_name='Bala Two', employee_id='CY-2', branch='Bengaluru')
        self.p1 = make_user('cy.p1@example.com', full_name='Pune One', employee_id='CY-3', branch='Pune')
        self.new = make_user('cy.new@example.com', full_name='New Joiner', employee_id='CY-4', branch='Bengaluru',
                             employment_status=User.EMPLOYMENT_STATUS_PROBATION)
        User.objects.exclude(pk=self.new.pk).update(employment_status=User.EMPLOYMENT_STATUS_CONFIRMED)
        self.cycle = CaseCycle.objects.create(name='Annual 2026', period_start=date(2026, 1, 1), period_end=date(2026, 12, 31),
                                              created_by=self.admin)

    def rule(self, kind, value='', exclude=False):
        CycleScopeRule.objects.create(cycle=self.cycle, kind=kind, value=str(value), is_exclude=exclude)

    def names(self):
        return sorted(person.full_name for person in participants(self.cycle))


class ScopeTests(CycleFixture):
    def test_branch_plus_person_minus_team_and_probation(self):
        self.rule('branch', 'Bengaluru')
        self.rule('person', self.p1.pk)
        self.rule('team', self.lead.pk, exclude=True)
        # Bengaluru = Lata, Bala One, Bala Two, New Joiner; minus Lata's team (Bala One); minus probation (New Joiner); plus Pune One.
        self.assertEqual(self.names(), ['Bala Two', 'Lata Lead', 'Pune One'])

    def test_no_include_rule_means_nobody(self):
        self.rule('person', self.p1.pk, exclude=True)
        self.assertEqual(self.names(), [])


class LifecycleTests(CycleFixture):
    def test_launch_opens_one_review_each_then_stop_closes_them(self):
        self.rule('company')
        result = launch(self.cycle, actor=self.admin)
        self.assertEqual(result['opened'], 4)            # everyone confirmed except the Admin launching it
        self.assertIn('Asha Admin', result['skipped'])
        self.assertEqual(ReviewCase.objects.filter(cycle=self.cycle, case_type=CASE_CYCLE).count(), 4)
        with self.assertRaises(CaseError):
            launch(self.cycle, actor=self.admin)
        with self.assertRaises(CaseError):                # cannot close while reviews are open
            set_status(self.cycle, actor=self.admin, action='close', reason='done')
        set_status(self.cycle, actor=self.admin, action='stop', reason='Budget frozen')
        self.assertFalse(ReviewCase.objects.filter(cycle=self.cycle).exclude(status=CASE_CLOSED).exists())

    def test_rules_are_locked_after_launch_and_only_admin_reaches_cycles(self):
        self.rule('person', self.b2.pk)
        launch(self.cycle, actor=self.admin)
        response = _api(self.admin).post(f'/api/performance/cases/cycles/{self.cycle.pk}/rules/', {'kind': 'company'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(_api(self.b2).get('/api/performance/cases/cycles/').status_code, 403)


class ResultTests(CaseFixture):
    def setUp(self):
        super().setUp()
        step = self.ask(self.manager, role='reporting_manager')
        submit(step, self.manager, answers={}, rating=3, comment='SECRET manager view')
        decide_case(self.case, actor=self.admin, rating=4, note='Strong year on site.')

    def test_nothing_reaches_the_employee_until_shared_and_then_never_the_inputs(self):
        url = f'/api/performance/cases/{self.case.pk}/'
        self.assertEqual(_api(self.employee).get(url).status_code, 404)
        self.assertEqual(_api(self.employee).get('/api/performance/cases/my-results/').json()['data']['count'], 0)
        with self.captureOnCommitCallbacks(execute=True):
            share_result(self.case, actor=self.admin)
        body = _api(self.employee).get(url).json()['data']
        self.assertEqual((body['viewer'], body['result']['rating']), ('employee', 4))
        self.assertNotIn('SECRET', str(body))
        self.assertTrue(Notification.objects.filter(user=self.employee, reference_id=str(self.case.pk)).exists())
        ack = _api(self.employee).post(f'/api/performance/cases/{self.case.pk}/acknowledge/')
        self.assertIsNotNone(ack.json()['data']['acknowledged_at'])

    def test_pdfs_employee_never_gets_the_admin_copy(self):
        self.assertTrue(review_pdf(self.case, for_admin=True).startswith(b'%PDF'))
        self.assertEqual(_api(self.employee).get(f'/api/performance/cases/{self.case.pk}/pdf/').status_code, 404)
        share_result(self.case, actor=self.admin)
        response = _api(self.employee).get(f'/api/performance/cases/{self.case.pk}/pdf/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('result.pdf', response['Content-Disposition'])
        self.assertIn('admin.pdf', _api(self.admin).get(f'/api/performance/cases/{self.case.pk}/pdf/')['Content-Disposition'])


class ReminderAndSettingsTests(CaseFixture):
    def test_overdue_input_is_reminded_once_a_day_and_not_while_paused(self):
        step = self.ask(self.manager, role='reporting_manager')
        step.due_date = timezone.localdate() - timedelta(days=3)
        step.save(update_fields=['due_date'])
        self.assertEqual(run_reminders()['inputs'], 1)
        self.assertEqual(run_reminders()['inputs'], 0)      # not twice the same day
        later = timezone.localdate() + timedelta(days=2)
        cycle = CaseCycle.objects.create(name='C', period_start=date(2026, 1, 1), period_end=date(2026, 12, 31), status=CYCLE_PAUSED)
        ReviewCase.objects.filter(pk=self.case.pk).update(cycle=cycle)
        self.assertEqual(run_reminders(today=later)['inputs'], 0)
        CaseCycle.objects.filter(pk=cycle.pk).update(status=CYCLE_LIVE)
        self.assertEqual(run_reminders(today=later)['inputs'], 1)

    def test_admin_changes_the_probation_alert_days(self):
        self.assertEqual(alert_days(), 7)
        response = _api(self.admin).put('/api/performance/cases/settings/', {'probation_alert_days': 10}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(alert_days(), 10)
        self.assertEqual(_api(self.admin).put('/api/performance/cases/settings/', {'probation_alert_days': 0}, format='json').status_code, 400)
        self.assertEqual(ReviewSettings.objects.count(), 1)

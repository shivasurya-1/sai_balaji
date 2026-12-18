"""
Probation reviews: the daily rule (a week before the end, Admin alerted, once), and Admin's three outcomes applied through the
app's own paths — confirmed, extended (probation end moves), not confirmed (a separation request opens). A failing outcome
undoes the whole decision. While confirmation is automatic (Settings > Leave rules) the confirm outcome is refused.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import User
from apps.hrms.models import SeparationRequest
from apps.hrms.services_leave_rules import probation_end, rules
from apps.notifications.models import Notification
from apps.performance.models_cycles import ReviewSettings
from apps.performance.models_cases import CASE_DECIDED, CASE_OPEN, CASE_PROBATION, ReviewCase
from apps.performance.services_case_probation import extensions_of, open_probation_case, probation_pipeline, run_probation_rule
from apps.performance.services_case_reminders import remind_admin_overdue_probation
from apps.performance.services_cases import CaseError, decide_case, open_case

ADMIN = make_role('review_admin', permission_codenames=['performance.admin', 'employees.confirm', 'employees.view'],
                  data_scope='company')


def joined_so_probation_ends_in(days: int):
    """The joining date that makes probation (Leave Rules days) end `days` from today."""
    length = rules().probation_days
    return timezone.localdate() + timedelta(days=days) - timedelta(days=max(length, 1) - 1)


class ProbationFixture(TestCase):
    def setUp(self):
        ReviewSettings.current()
        ReviewSettings.objects.update(probation_reviews_from=timezone.localdate() - timedelta(days=1000))
        self.admin = make_user('admin@example.com', role=ADMIN, full_name='Asha Admin')
        self.soon = make_user('soon@example.com', full_name='Soon Ending', employee_id='SB-P001',
                              date_of_joining=joined_so_probation_ends_in(3), employment_status=User.EMPLOYMENT_STATUS_PROBATION)
        self.later = make_user('later@example.com', full_name='Later Ending', employee_id='SB-P002',
                               date_of_joining=joined_so_probation_ends_in(20), employment_status=User.EMPLOYMENT_STATUS_PROBATION)


class DailyRuleTests(ProbationFixture):
    def test_opens_a_review_a_week_before_the_end_and_alerts_admin_once(self):
        with self.captureOnCommitCallbacks(execute=True):
            result = run_probation_rule()
        self.assertEqual(len(result['opened']), 1)
        case = ReviewCase.objects.get(employee=self.soon)
        self.assertEqual(case.case_type, CASE_PROBATION)
        self.assertEqual(case.due_date, probation_end(self.soon))
        self.assertIsNone(case.opened_by)  # opened by the rule, not a person
        self.assertTrue(Notification.objects.filter(user=self.admin, reference_id=str(case.pk)).exists())
        self.assertFalse(ReviewCase.objects.filter(employee=self.later).exists())
        self.assertEqual(run_probation_rule()['opened'], [])  # safe to run again

    def test_ends_already_past_are_not_opened_but_show_in_the_pipeline(self):
        overdue = make_user('late@example.com', full_name='Already Ended', employee_id='SB-P003',
                            date_of_joining=joined_so_probation_ends_in(-5), employment_status=User.EMPLOYMENT_STATUS_PROBATION)
        run_probation_rule()
        self.assertFalse(ReviewCase.objects.filter(employee=overdue).exists())
        row = next(item for item in probation_pipeline(30) if item['employee']['employee_id'] == 'SB-P003')
        self.assertEqual(row['days_left'], -5)
        self.assertIsNone(row['case_id'])

    def test_pipeline_search_narrows_by_name_or_employee_id(self):
        self.assertEqual([row['employee']['employee_id'] for row in probation_pipeline(30, 'soon')], ['SB-P001'])
        self.assertEqual([row['employee']['employee_id'] for row in probation_pipeline(30, 'sb-p002')], ['SB-P002'])
        self.assertEqual(len(probation_pipeline(30, '  ')), 2)

    def test_a_review_opened_after_the_end_is_due_today_not_in_the_past(self):
        overdue = make_user('past@example.com', full_name='Past End', employee_id='SB-P004',
                            date_of_joining=joined_so_probation_ends_in(-30), employment_status=User.EMPLOYMENT_STATUS_PROBATION)
        case = open_probation_case(overdue, actor=self.admin)
        self.assertEqual(case.due_date, timezone.localdate())
        self.assertEqual(case.period_end, probation_end(overdue))

    def test_confirmed_people_are_never_picked_up(self):
        User.objects.filter(pk=self.soon.pk).update(employment_status=User.EMPLOYMENT_STATUS_CONFIRMED)
        self.assertEqual(run_probation_rule()['opened'], [])


class OlderEmployeesTests(ProbationFixture):
    """Everyone loaded into the system starts as "Probation": people already working here must not get a probation review."""

    def setUp(self):
        super().setUp()
        ReviewSettings.objects.update(probation_reviews_from=self.later.date_of_joining)

    def test_only_people_who_joined_from_the_date_on_are_listed(self):
        self.assertEqual([row['employee']['employee_id'] for row in probation_pipeline(90)], ['SB-P002'])

    def test_no_review_is_opened_for_an_older_employee(self):
        self.assertEqual(run_probation_rule()['opened'], [])
        with self.assertRaises(CaseError):
            open_probation_case(self.soon, actor=self.admin)

    def test_admin_is_not_reminded_about_an_older_employees_review(self):
        open_case(employee=self.soon, actor=None, case_type=CASE_PROBATION, due_date=timezone.localdate() - timedelta(days=3))
        self.assertEqual(remind_admin_overdue_probation(timezone.localdate(), 1), 0)

    def test_admin_changes_the_date_in_settings(self):
        client = APIClient()
        client.force_authenticate(user=self.admin)
        url = reverse('review-settings')
        self.assertEqual(client.put(url, {'probation_reviews_from': '2026-02-31'}, format='json').status_code, 400)
        response = client.put(url, {'probation_reviews_from': self.soon.date_of_joining.isoformat()}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(probation_pipeline(90)), 2)


class OutcomeTests(ProbationFixture):
    def setUp(self):
        super().setUp()
        run_probation_rule()
        self.case = ReviewCase.objects.get(employee=self.soon)

    def _manual_confirmation(self):
        from apps.hrms.models_leave_rules import LeaveRuleSettings
        rules = LeaveRuleSettings.current()
        rules.auto_confirm_after_probation = False
        rules.save()

    def test_confirm_is_refused_while_confirmation_is_automatic(self):
        with self.assertRaises(CaseError):
            decide_case(self.case, actor=self.admin, rating=4, note='Good probation.', outcome='confirm')
        self.soon.refresh_from_db()
        self.assertEqual(self.soon.employment_status, User.EMPLOYMENT_STATUS_PROBATION)

    def test_confirm_applies_the_confirmation_from_the_probation_end(self):
        self._manual_confirmation()   # Settings > Leave rules: automatic confirmation switched off
        decide_case(self.case, actor=self.admin, rating=4, note='Good probation.', outcome='confirm')
        self.soon.refresh_from_db()
        self.assertEqual(self.soon.employment_status, User.EMPLOYMENT_STATUS_CONFIRMED)
        self.assertEqual(self.soon.confirmation_date, probation_end(self.soon))
        self.case.refresh_from_db()
        self.assertEqual(self.case.status, CASE_DECIDED)

    def test_extend_moves_the_probation_end_and_counts_the_extension(self):
        old_end = probation_end(self.soon)
        new_end = old_end + timedelta(days=60)
        decide_case(self.case, actor=self.admin, rating=2, note='Needs more time.', outcome='extend',
                    payload={'extend_to': new_end.isoformat()})
        self.soon.refresh_from_db()
        self.assertEqual(probation_end(self.soon), new_end)
        self.assertEqual(self.soon.employment_status, User.EMPLOYMENT_STATUS_PROBATION)  # still on probation
        self.assertEqual(extensions_of(self.soon), 1)

    def test_extend_must_move_the_end_later(self):
        with self.assertRaises(CaseError):
            decide_case(self.case, actor=self.admin, rating=2, note='x', outcome='extend',
                        payload={'extend_to': timezone.localdate().isoformat()})
        self.case.refresh_from_db()
        self.assertEqual(self.case.status, CASE_OPEN)  # nothing half-saved

    def test_not_confirm_opens_a_termination_separation_request(self):
        decide_case(self.case, actor=self.admin, rating=1, note='Did not meet the role.', outcome='not_confirm')
        separation = SeparationRequest.objects.get(employee=self.soon)
        self.assertEqual(separation.separation_type, 'termination')
        self.assertIn(self.case.number, separation.reason_note)
        self.assertEqual(self.case.decision.payload['separation_id'], str(separation.pk))

    def test_a_failing_outcome_undoes_the_whole_decision(self):
        User.objects.filter(pk=self.soon.pk).update(employment_status=User.EMPLOYMENT_STATUS_CONFIRMED)
        with self.assertRaises(CaseError):
            decide_case(self.case, actor=self.admin, rating=4, note='x', outcome='confirm')
        self.case.refresh_from_db()
        self.assertEqual(self.case.status, CASE_OPEN)
        self.assertFalse(hasattr(self.case, 'decision') and self.case.decision)

    def test_an_individual_review_only_records_a_decision(self):
        other = make_user('general@example.com', full_name='General Review', employee_id='SB-G001')
        case = open_case(employee=other, actor=self.admin)
        with self.assertRaises(CaseError):
            decide_case(case, actor=self.admin, rating=4, note='x', outcome='confirm')

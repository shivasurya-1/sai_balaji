"""
Review Cases: Admin-only control, the step chain, drafts and submits, deciding and closing (services + API).
Visibility (who sees which input) has its own file: tests_case_visibility.py.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.notifications.models import Notification
from apps.performance.models_cases import CASE_DECIDED, CASE_OPEN, REQ_CANCELLED, REQ_SUBMITTED, CaseEvent, Questionnaire
from apps.performance.services_case_inputs import StepSpec, save_draft, send_steps, submit
from apps.performance.services_cases import CaseError, close_case, decide_case, open_case

ADMIN = make_role('review_admin', permission_codenames=['performance.admin'], data_scope='company')  # as the Admin preset


def soon(days: int = 5):
    return timezone.localdate() + timedelta(days=days)


class CaseFixture(TestCase):
    def setUp(self):
        self.admin = make_user('admin@example.com', role=ADMIN, full_name='Asha Admin')
        self.manager = make_user('manager@example.com', full_name='Kiran Manager')
        self.branch_admin = make_user('branch@example.com', full_name='Rahul Branch')
        self.employee = make_user('ravi@example.com', full_name='Ravi Teja', employee_id='SB-T001', reporting_manager=self.manager)
        self.case = open_case(employee=self.employee, actor=self.admin)

    def ask(self, person, role='other', share=(), hide=(), questionnaire=None):
        return send_steps(self.case, [StepSpec(person=person, role=role, due_date=soon(), share_ids=list(share),
                                               hide_author_ids=list(hide), questionnaire_id=questionnaire)],
                          actor=self.admin)[0]


class OpenAndControlTests(CaseFixture):
    def test_opening_numbers_the_case_and_records_who_opened_it(self):
        self.assertEqual(self.case.status, CASE_OPEN)
        self.assertRegex(self.case.number, r'^REV-\d{4}-0001$')
        self.assertTrue(CaseEvent.objects.filter(case=self.case, kind='opened').exists())

    def test_one_open_review_per_person_and_type(self):
        with self.assertRaises(CaseError):
            open_case(employee=self.employee, actor=self.admin)

    def test_an_admin_cannot_review_themselves(self):
        with self.assertRaises(CaseError) as raised:
            open_case(employee=self.admin, actor=self.admin)
        self.assertEqual(raised.exception.http_status, 403)

    def test_only_admin_may_start_send_decide_or_close_through_the_api(self):
        client = APIClient()
        client.force_authenticate(self.manager)
        case_url = reverse('review-case-detail', args=[self.case.pk])
        self.assertEqual(client.post(reverse('review-case-list'), {'employee': 'SB-T001'}, format='json').status_code, 403)
        self.assertEqual(client.get(reverse('review-case-list')).status_code, 403)
        self.assertEqual(client.post(reverse('review-case-steps', args=[self.case.pk]), {'people': []}, format='json').status_code, 403)
        self.assertEqual(client.post(reverse('review-case-decide', args=[self.case.pk]), {'note': 'x'}, format='json').status_code, 403)
        self.assertEqual(client.post(reverse('review-case-close', args=[self.case.pk]), {'reason': 'x'}, format='json').status_code, 403)
        self.assertEqual(client.get(case_url).status_code, 404)  # not asked: the review is invisible

    def test_admin_starts_a_review_through_the_api(self):
        other = make_user('new@example.com', full_name='New Person', employee_id='SB-T002')
        client = APIClient()
        client.force_authenticate(self.admin)
        response = client.post(reverse('review-case-list'), {'employee': 'SB-T002', 'title': 'Mid-year check'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['data']['employee']['name'], other.full_name)
        self.assertEqual(response.data['data']['viewer'], 'admin')


class StepTests(CaseFixture):
    def test_a_step_notifies_the_person_and_is_on_their_task_list(self):
        with self.captureOnCommitCallbacks(execute=True):  # alerts go out only once the step is saved for good
            self.ask(self.employee, role='employee')
        self.assertTrue(Notification.objects.filter(user=self.employee, notification_type='review_request').exists())
        client = APIClient()
        client.force_authenticate(self.employee)
        tasks = client.get(reverse('review-case-tasks')).data['data']['results']
        self.assertEqual([task['kind'] for task in tasks], ['input'])
        self.assertIn('your own work', tasks[0]['title'])

    def test_steps_sent_together_share_a_step_number_and_the_next_send_is_the_next_step(self):
        first = send_steps(self.case, [StepSpec(person=self.manager, role='reporting_manager', due_date=soon()),
                                        StepSpec(person=self.branch_admin, role='branch_admin', due_date=soon())],
                           actor=self.admin)
        self.assertEqual({step.step_no for step in first}, {1})
        self.assertEqual(self.ask(self.employee).step_no, 2)

    def test_rules_for_sending(self):
        self.ask(self.manager)
        with self.assertRaises(CaseError):
            self.ask(self.manager)  # already waiting on this review
        with self.assertRaises(CaseError):
            send_steps(self.case, [StepSpec(person=self.branch_admin, role='other', due_date=timezone.localdate() - timedelta(days=1))],
                       actor=self.admin)
        waiting = self.case.requests.get(person=self.manager)
        with self.assertRaises(CaseError):
            self.ask(self.branch_admin, share=[waiting.pk])  # only inputs already received can be shown

    def test_draft_then_submit_with_the_optional_questionnaire(self):
        questionnaire = Questionnaire.objects.get(name='Work performance')
        step = self.ask(self.manager, questionnaire=questionnaire.pk)
        self.assertEqual(len(step.questions), 4)
        save_draft(step, self.manager, answers={'quality': 4}, rating=None, comment='half done')
        with self.assertRaises(CaseError):
            submit(step, self.manager, answers={'quality': 4}, rating=4, comment='')  # "Delivers on time" is required
        with self.captureOnCommitCallbacks(execute=True):
            step = submit(step, self.manager, answers={'quality': 4, 'delivery': 3}, rating=4, comment='Reliable.')
        self.assertEqual(step.status, REQ_SUBMITTED)
        self.assertTrue(Notification.objects.filter(user=self.admin, notification_type='review_update').exists())

    def test_nobody_else_can_answer_a_step(self):
        step = self.ask(self.manager)
        with self.assertRaises(CaseError):
            submit(step, self.branch_admin, answers={}, rating=3, comment='not mine')

    def test_admin_gets_a_next_step_task_once_nothing_is_waiting(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        kinds = [task['kind'] for task in client.get(reverse('review-case-tasks')).data['data']['results']]
        self.assertEqual(kinds, ['next_step'])
        step = self.ask(self.manager)
        kinds = [task['kind'] for task in client.get(reverse('review-case-tasks')).data['data']['results']]
        self.assertEqual(kinds, [])
        submit(step, self.manager, answers={}, rating=4, comment='ok')
        kinds = [task['kind'] for task in client.get(reverse('review-case-tasks')).data['data']['results']]
        self.assertEqual(kinds, ['next_step'])


class DecideAndCloseTests(CaseFixture):
    def test_deciding_withdraws_waiting_requests_and_ends_the_review(self):
        step = self.ask(self.manager)
        decide_case(self.case, actor=self.admin, rating=4, note='Good year.')
        step.refresh_from_db()
        self.case.refresh_from_db()
        self.assertEqual(step.status, REQ_CANCELLED)
        self.assertEqual(self.case.status, CASE_DECIDED)
        self.assertEqual(self.case.decision.rating, 4)
        with self.assertRaises(CaseError):
            self.ask(self.branch_admin)

    def test_a_decision_needs_a_note_and_a_valid_rating(self):
        with self.assertRaises(CaseError):
            decide_case(self.case, actor=self.admin, rating=4, note='  ')
        with self.assertRaises(CaseError):
            decide_case(self.case, actor=self.admin, rating=7, note='x')

    def test_closing_needs_a_reason(self):
        with self.assertRaises(CaseError):
            close_case(self.case, actor=self.admin, reason='')
        close_case(self.case, actor=self.admin, reason='Left the company')
        self.case.refresh_from_db()
        self.assertEqual(self.case.close_reason, 'Left the company')

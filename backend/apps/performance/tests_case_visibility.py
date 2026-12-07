"""
Who sees which input on a Review Case (decision of 3 Dec 2026): Admin sees every input; a person asked sees their own step and
exactly the inputs Admin shared with them (name hidden if Admin chose); nobody else sees the case at all. Checked through the
real API, the way a browser would ask.
"""
from django.urls import reverse
from rest_framework.test import APIClient

from apps.performance.models_cases import InputView
from apps.performance.services_case_inputs import submit
from apps.performance.tests_cases import CaseFixture


class VisibilityTests(CaseFixture):
    """X (the employee) → manager (sees X's input) → branch admin (sees nothing), as in the example that shaped the design."""

    def setUp(self):
        super().setUp()
        self.self_step = self.ask(self.employee, role='employee')
        submit(self.self_step, self.employee, answers={}, rating=4, comment='I finished the LT panel work.')
        self.manager_step = self.ask(self.manager, role='reporting_manager', share=[self.self_step.pk])
        submit(self.manager_step, self.manager, answers={}, rating=3, comment='Needs to improve reporting.')
        self.branch_step = self.ask(self.branch_admin, role='branch_admin')

    def case_as(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client.get(reverse('review-case-detail', args=[self.case.pk]))

    def comments(self, response):
        return sorted(item['comment'] for item in response.data['data']['inputs'])

    def test_admin_sees_every_input_and_the_whole_case(self):
        data = self.case_as(self.admin).data['data']
        self.assertEqual(data['viewer'], 'admin')
        self.assertEqual(self.comments(self.case_as(self.admin)), ['I finished the LT panel work.', 'Needs to improve reporting.'])
        self.assertEqual(len(data['steps']), 3)
        self.assertIn('events', data)

    def test_the_manager_sees_only_the_employees_input_that_was_shared(self):
        response = self.case_as(self.manager)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['data']['viewer'], 'participant')
        self.assertEqual(self.comments(response), ['I finished the LT panel work.'])
        self.assertNotIn('steps', response.data['data'])
        self.assertNotIn('waiting', response.data['data'])  # would reveal that others were asked

    def test_the_branch_admin_sees_no_earlier_input(self):
        response = self.case_as(self.branch_admin)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.comments(response), [])
        self.assertEqual(len(response.data['data']['my_steps']), 1)

    def test_the_employee_never_sees_the_managers_input(self):
        self.assertEqual(self.comments(self.case_as(self.employee)), [])

    def test_someone_never_asked_cannot_open_the_case(self):
        from apps.accounts.factories import make_user
        outsider = make_user('outsider@example.com', full_name='Not Asked')
        self.assertEqual(self.case_as(outsider).status_code, 404)

    def test_a_hidden_author_stays_hidden(self):
        from apps.accounts.factories import make_user
        reviewer = make_user('peer@example.com', full_name='Peer Person')
        self.ask(reviewer, share=[self.manager_step.pk], hide=[self.manager_step.pk])
        inputs = self.case_as(reviewer).data['data']['inputs']
        self.assertEqual(len(inputs), 1)
        self.assertEqual(inputs[0]['author'], 'Name hidden')
        self.assertEqual(inputs[0]['role_label'], 'Hidden')

    def test_every_view_of_someone_elses_input_is_logged(self):
        self.case_as(self.manager)
        self.assertTrue(InputView.objects.filter(source=self.self_step, viewer=self.manager).exists())
        self.assertFalse(InputView.objects.filter(source=self.manager_step, viewer=self.manager).exists())  # own input

    def test_a_person_can_only_open_their_own_step(self):
        client = APIClient()
        client.force_authenticate(self.manager)
        url = reverse('review-case-request', args=[self.branch_step.pk])
        self.assertEqual(client.get(url).status_code, 404)
        self.assertEqual(client.post(reverse('review-case-request-submit', args=[self.branch_step.pk]),
                                     {'rating': 5, 'comment': 'x'}, format='json').status_code, 404)

"""Review Cases inside the reviewer's data scope, what people asked for input may see, and sharing a turned-down pay change."""
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.tests_data_scope import _branch
from apps.performance.models_cases import OUTCOME_NO_CHANGE, CaseDecision
from apps.performance.services_case_evidence import work_evidence
from apps.performance.services_case_results import employee_result, share_result
from apps.performance.services_cases import decide_case, open_case

BRANCH_ADMIN = make_role('rv_branch_admin', permission_codenames=['performance.admin'])   # own branch only (default scope)
COMPANY_ADMIN = make_role('rv_company_admin', permission_codenames=['performance.admin'], data_scope='company')


def _as(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


class ReviewScopeTests(TestCase):
    def setUp(self):
        home, other = _branch('Review Home'), _branch('Review Other')
        self.company_admin = make_user('rvs-co@example.com', role=COMPANY_ADMIN, full_name='Company Admin')
        self.branch_admin = make_user('rvs-br@example.com', role=BRANCH_ADMIN, full_name='Branch Admin',
                                      branch=home.branch_name, branch_fk=home)
        self.local = make_user('rvs-local@example.com', employee_id='RVS1', full_name='Local Person',
                               branch=home.branch_name, branch_fk=home)
        self.far = make_user('rvs-far@example.com', employee_id='RVS2', full_name='Far Person',
                             branch=other.branch_name, branch_fk=other)
        self.far_case = open_case(employee=self.far, actor=self.company_admin)

    def test_a_branch_reviewer_sees_only_their_branch(self):
        listed = _as(self.branch_admin).get(reverse('review-case-list')).data['data']['results']
        self.assertNotIn(self.far_case.number, [row['number'] for row in listed])
        self.assertEqual(_as(self.branch_admin).get(reverse('review-case-detail', args=[self.far_case.pk])).status_code, 404)
        decide = _as(self.branch_admin).post(reverse('review-case-decide', args=[self.far_case.pk]), {'outcome': 'recorded'}, format='json')
        self.assertEqual(decide.status_code, 404)

    def test_a_branch_reviewer_cannot_start_a_review_outside_the_branch(self):
        far = _as(self.branch_admin).post(reverse('review-case-list'), {'employee': 'RVS2'}, format='json')
        self.assertEqual(far.status_code, 400)
        local = _as(self.branch_admin).post(reverse('review-case-list'), {'employee': 'RVS1'}, format='json')
        self.assertEqual(local.status_code, 201)

    def test_the_company_admin_sees_every_branch(self):
        self.assertEqual(_as(self.company_admin).get(reverse('review-case-detail', args=[self.far_case.pk])).status_code, 200)

    def test_people_asked_for_input_see_total_leave_and_no_earlier_ratings(self):
        evidence = work_evidence(self.far_case, include_pay=False)
        self.assertEqual(evidence['previous_reviews'], [])
        self.assertTrue(all(row['type'] == 'Leave' for row in evidence['leave']))
        self.assertNotIn('current_annual_ctc', evidence)


class TurnedDownPayChangeTests(TestCase):
    def test_a_turned_down_change_can_be_shared_and_shows_as_no_change(self):
        admin = make_user('rvs-admin2@example.com', role=COMPANY_ADMIN, full_name='Admin Two')
        employee = make_user('rvs-emp2@example.com', employee_id='RVS3', full_name='Person Three')
        case = open_case(employee=employee, actor=admin)
        decide_case(case, actor=admin, rating=3, note='Good year', effective_date=None, outcome='recorded', payload=None)
        CaseDecision.objects.filter(case=case).update(payload={'action_request_id': 'x', 'action_status': 'rejected',
                                                               'annual_ctc': '900000'})
        share_result(case, actor=admin)
        case.refresh_from_db()
        result = employee_result(case)
        self.assertEqual(result['outcome'], OUTCOME_NO_CHANGE)
        self.assertIsNone(result['new_ctc'])

"""QA: "Duplicate leave types are being created." The only guard was the derived key, so "Casual Leave" (key casual_leave)
sat beside the built-in casual, which is shown as "Casual Leave", and "Study  Leave" (two spaces) beside "Study Leave".
A new leave type is now refused when its name means the same as any existing one."""
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import User
from apps.hrms.models import LeavePolicy
from apps.hrms.serializers import leave_type_key_for


class LeaveTypeKeyTests(SimpleTestCase):
    def test_runs_of_spaces_and_hyphens_give_one_underscore(self):
        for label in ('Study Leave', 'Study  Leave', 'Study - Leave', ' study-leave '):
            self.assertEqual(leave_type_key_for(label), 'study_leave')


class CreatingADuplicateLeaveTypeTests(TestCase):
    def setUp(self):
        cache.clear()
        admin = make_user('leave-dup-admin@test.com', make_role('r_leavedup', permission_codenames=['settings.edit']), full_name='Admin',
                          employee_id='LD1', onboarding_status=User.ONBOARDING_COMPLETE)
        self.client = APIClient()
        self.client.force_authenticate(user=admin)
        self.client.get('/api/leave/policy/')   # seeds the built-in types, as opening the settings page does

    def create(self, label):
        return self.client.post('/api/leave/policy/', {'leave_type_label': label, 'annual_days': 2}, format='json')

    def test_a_built_in_type_cannot_be_created_again_under_its_display_name(self):
        for label in ('Casual Leave', 'casual leave', 'Casual-Leave', 'Casual', 'Earned Leave', 'Sick Leave'):
            response = self.create(label)
            self.assertEqual(response.status_code, 400, label)
            self.assertIn('already exists', response.data['message'])
        self.assertFalse(LeavePolicy.objects.filter(leave_type__in=['casual_leave', 'earned_leave', 'sick_leave']).exists())

    def test_a_custom_type_cannot_be_created_twice_with_different_spacing_or_case(self):
        self.assertEqual(self.create('Study Leave').status_code, 201)
        for label in ('Study  Leave', 'study - leave', 'STUDY LEAVE', 'Study'):
            self.assertEqual(self.create(label).status_code, 400, label)
        self.assertEqual(LeavePolicy.objects.filter(leave_type_label__iexact='study leave').count(), 1)

    def test_an_inactive_type_still_holds_its_name(self):
        self.assertEqual(self.create('Marriage Leave').status_code, 201)
        LeavePolicy.objects.filter(leave_type='marriage_leave').update(is_active=False)
        self.assertEqual(self.create('Marriage Leave').status_code, 400)

    def test_a_genuinely_new_type_is_still_created_with_a_tidy_name_and_key(self):
        response = self.create('  Election   Duty Leave ')
        self.assertEqual(response.status_code, 201, response.data)
        policy = LeavePolicy.objects.get(leave_type='election_duty_leave')
        self.assertEqual(policy.leave_type_label, 'Election Duty Leave')

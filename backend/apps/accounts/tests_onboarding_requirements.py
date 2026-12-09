"""Settings → Onboarding fields switches (OnboardingRequirementSettings): Annual CTC required at hire, and
"Require at least one qualification". The Hire wizard's own checks are in tests_hire_wizard."""
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import EducationRecord, OnboardingRequirementSettings, User
from apps.accounts.views.shared import _missing_education_experience

URL = '/api/onboarding/requirements/'


class OnboardingRequirementSettingsApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = make_user('req-admin@test.com', make_role('r_req_admin', permission_codenames=['settings.view', 'settings.edit']),
                               employee_id='RQ1', onboarding_status=User.ONBOARDING_COMPLETE)
        self.employee = make_user('req-emp@test.com', make_role('r_req_emp'), employee_id='RQ2',
                                  onboarding_status=User.ONBOARDING_COMPLETE)
        self.client = APIClient()

    def test_defaults_are_ctc_required_and_education_optional(self):
        self.client.force_authenticate(user=self.employee)
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['data']['annual_ctc_required'])
        self.assertFalse(response.data['data']['education_entry_required'])

    def test_a_settings_editor_can_change_both_switches(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(URL, {'annual_ctc_required': False, 'education_entry_required': True}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        saved = OnboardingRequirementSettings.get()
        self.assertEqual((saved.annual_ctc_required, saved.education_entry_required, saved.updated_by), (False, True, self.admin))

    def test_someone_without_settings_edit_cannot_change_them(self):
        self.client.force_authenticate(user=self.employee)
        response = self.client.patch(URL, {'annual_ctc_required': False}, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertTrue(OnboardingRequirementSettings.get().annual_ctc_required)


class SelfOnboardingEducationSwitchTests(TestCase):
    def setUp(self):
        self.user = make_user('req-new@test.com', make_role('r_req_new'), employee_id='RQ3')

    def test_no_qualification_is_fine_while_the_switch_is_off(self):
        self.assertEqual(_missing_education_experience(self.user), [])

    def test_the_switch_demands_one_qualification_with_an_institution(self):
        OnboardingRequirementSettings.objects.update_or_create(pk=1, defaults={'education_entry_required': True})
        self.assertEqual(_missing_education_experience(self.user), ['At least one education entry (institution name)'])
        EducationRecord.objects.create(employee=self.user, level='bachelors', institution='Osmania University')
        self.assertEqual(_missing_education_experience(self.user), [])

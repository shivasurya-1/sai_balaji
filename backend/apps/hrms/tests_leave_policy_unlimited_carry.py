"""Casual leave carries forward with no limit, so its maximum days is 0. Saving or switching it on and off must still work."""
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_user
from apps.hrms.models import LeavePolicy


class UnlimitedCarryForwardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.client.force_authenticate(make_user('unlimited-cf@example.com', employee_id='UCF1', is_superuser=True))
        self.policy, _ = LeavePolicy.objects.update_or_create(leave_type='casual', defaults={
            'annual_days': 12, 'can_carry_forward': True, 'carry_forward_type': 'unlimited', 'max_carry_forward_days': 0, 'is_active': True,
        })

    def _put(self, **body):
        return self.client.put('/api/leave/policy/casual/', body, format='json')

    def test_an_unlimited_type_can_be_switched_off_and_edited(self):
        self.assertEqual(self._put(is_active=False).status_code, 200)
        response = self._put(annual_days=14, can_carry_forward=True, max_carry_forward_days=0)
        self.assertEqual(response.status_code, 200, response.content)
        self.policy.refresh_from_db()
        self.assertEqual((self.policy.is_active, self.policy.annual_days, self.policy.carry_forward_type), (False, 14, 'unlimited'))

    def test_a_limited_type_still_needs_a_maximum(self):
        self.assertEqual(self._put(carry_forward_type='limited', max_carry_forward_days=0).status_code, 400)
        self.assertEqual(self._put(carry_forward_type='limited', max_carry_forward_days=10).status_code, 200)

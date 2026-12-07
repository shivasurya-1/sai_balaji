"""Stage 1 tests: same-day emergency leave, l2_pending monthly cap, probation LWP, and comp-off expiry schedule."""
from datetime import date, timedelta
from types import SimpleNamespace

from django.conf import settings
from django.test import TestCase

from apps.accounts.factories import make_user
from apps.hrms.models import LeavePolicy, LeaveRequest, REQ_L2_PENDING
from apps.hrms.services_leave_rules import emergency_leave_refusal, emergency_leaves_in_month
from apps.hrms.views.leave_shared import _validate_leave_policy


class Stage1LeaveFixesTests(TestCase):
    def test_same_day_emergency_leave_bypasses_minimum_notice_period(self):
        emp = make_user('s1.emerg@example.com', employee_id='S1001', date_of_joining=date(2024, 1, 1))
        policy = LeavePolicy(leave_type='casual', minimum_notice_period=1, allow_probation_leave=False)
        today = date(2026, 11, 10)
        # Regular CL same-day is blocked by 1-day advance notice.
        regular_err = _validate_leave_policy(policy, emp, 'full_day', 1, today, today, None, today, is_emergency=False)
        self.assertIsNotNone(regular_err)
        self.assertIn('advance notice', regular_err)
        # Emergency CL same-day is allowed.
        emerg_err = _validate_leave_policy(policy, emp, 'full_day', 1, today, today, None, today, is_emergency=True)
        self.assertIsNone(emerg_err)

    def test_l2_pending_emergency_leave_counts_toward_monthly_cap(self):
        emp = make_user('s1.l2cap@example.com', employee_id='S1002', date_of_joining=date(2024, 1, 1))
        LeaveRequest.objects.create(
            employee=emp, leave_type='casual', start_date=date(2026, 11, 2), end_date=date(2026, 11, 2),
            total_days=1, reason='family', status='approved', is_emergency=True,
        )
        LeaveRequest.objects.create(
            employee=emp, leave_type='casual', start_date=date(2026, 11, 8), end_date=date(2026, 11, 8),
            total_days=1, reason='medical', status=REQ_L2_PENDING, is_emergency=True,
        )
        self.assertEqual(emergency_leaves_in_month(emp, date(2026, 11, 15)), 2)
        refusal = emergency_leave_refusal(emp, date(2026, 11, 15), 'casual')
        self.assertIsNotNone(refusal)
        self.assertIn('Only 2 emergency leaves', refusal)

    def test_lwp_allowed_during_probation_while_paid_leave_blocked(self):
        today = date(2026, 11, 10)
        probationer = make_user('s1.prob@example.com', employee_id='S1003', date_of_joining=today - timedelta(days=30))
        cl_policy = LeavePolicy(leave_type='casual', allow_probation_leave=False)
        lwp_policy = LeavePolicy(leave_type='lwp', allow_probation_leave=False)
        # Paid CL stays blocked during 200-day probation.
        cl_err = _validate_leave_policy(cl_policy, probationer, 'full_day', 1, today, today, None, today)
        self.assertIsNotNone(cl_err)
        self.assertIn('probation', cl_err)
        # Unpaid LWP is allowed even when allow_probation_leave is False on an existing DB row.
        lwp_err = _validate_leave_policy(lwp_policy, probationer, 'full_day', 1, today, today, None, today)
        self.assertIsNone(lwp_err)

    def test_comp_off_expiry_is_scheduled_in_celery_beat(self):
        self.assertIn('expire-comp-off-lots', settings.CELERY_BEAT_SCHEDULE)
        self.assertEqual(
            settings.CELERY_BEAT_SCHEDULE['expire-comp-off-lots']['task'],
            'apps.hrms.tasks.expire_comp_off_lots_daily',
        )

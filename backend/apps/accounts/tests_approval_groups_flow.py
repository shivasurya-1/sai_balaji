"""Approval groups end to end through the real leave and attendance-correction endpoints (rows of the client's table)."""
from __future__ import annotations

import datetime

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.approval_groups_testkit import World
from apps.hrms.models import REQ_APPROVED, REQ_L2_PENDING, REQ_PENDING, LeaveBalance, LeavePolicy, LeaveRequest

LEAVE_DAY = datetime.date(2030, 3, 4)   # a Monday, far enough ahead for any notice rule


class _Flow(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()
        cls.w.build_groups()
        LeavePolicy.objects.update_or_create(leave_type='casual', defaults={
            'annual_days': 12, 'is_active': True, 'minimum_notice_period': 0, 'maximum_consecutive_days': 0,
            'minimum_service_period': 0, 'applicable_gender': 'all', 'allow_probation_leave': True,
        })

    def setUp(self):
        cache.clear()

    def as_user(self, user) -> APIClient:
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def apply_leave(self, employee) -> LeaveRequest:
        LeaveBalance.objects.get_or_create(employee=employee, leave_type='casual', year=2030, defaults={'total_days': 12, 'used_days': 0})
        response = self.as_user(employee).post(reverse('leave-request-list'), {
            'leave_type': 'casual', 'duration': 'full_day', 'start_date': LEAVE_DAY.isoformat(), 'end_date': LEAVE_DAY.isoformat(),
            'reason': 'Family function at home',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.json())
        return LeaveRequest.objects.get(pk=response.json()['data']['id'])

    def decide_leave(self, approver, leave, action='approve'):
        return self.as_user(approver).post(reverse('leave-request-approve', args=[leave.pk]), {'action': action, 'remarks': 'ok'}, format='json')


class LeaveFlowTests(_Flow):
    def test_ho_department_employee_department_head_then_head_office_hr(self):
        leave = self.apply_leave(self.w.accountant)
        self.assertEqual((leave.status, leave.l1_approver), (REQ_PENDING, self.w.dept_head))
        self.assertEqual(self.decide_leave(self.w.ho_pm, leave).status_code, 403)            # not their request to decide
        self.assertEqual(self.decide_leave(self.w.dept_head, leave).status_code, 200)
        leave.refresh_from_db()
        self.assertEqual(leave.status, REQ_L2_PENDING)
        self.assertEqual(self.decide_leave(self.w.ho_hr, leave).status_code, 200)
        leave.refresh_from_db()
        self.assertEqual(leave.status, REQ_APPROVED)

    def test_department_head_head_office_hr_then_ed(self):
        leave = self.apply_leave(self.w.dept_head)
        self.assertEqual(leave.status, REQ_PENDING)                                          # not skipped as a manager
        self.assertEqual(self.decide_leave(self.w.ho_hr_two, leave).status_code, 200)
        leave.refresh_from_db()
        self.assertEqual((leave.status, leave.l2_approver), (REQ_L2_PENDING, self.w.ed))
        self.assertEqual(self.decide_leave(self.w.ed, leave).status_code, 200)
        leave.refresh_from_db()
        self.assertEqual(leave.status, REQ_APPROVED)

    def test_regional_employee_either_regional_admin_then_head_office_hr(self):
        leave = self.apply_leave(self.w.blr_clerk)
        other = self.w.ra2 if leave.l1_approver == self.w.ra1 else self.w.ra1
        queue = self.as_user(other).get(reverse('leave-request-list'), {'scope': 'team', 'status': 'pending'})
        self.assertIn(str(leave.pk), str(queue.json()))                                         # the other admin sees it too
        self.assertEqual(self.decide_leave(self.w.branch_hr, leave).status_code, 403)
        self.assertEqual(self.decide_leave(other, leave).status_code, 200)
        leave.refresh_from_db()
        self.assertEqual(leave.status, REQ_L2_PENDING)

    def test_power_controls_director_decides_alone_and_head_office_hr_is_told(self):
        from apps.notifications.models import Notification

        leave = self.apply_leave(self.w.pwc_engineer)
        self.assertEqual((leave.l1_approver, leave.l2_approver), (self.w.director, None))
        informed = Notification.objects.filter(user=self.w.ho_hr, reference_id=str(leave.pk))
        self.assertTrue(informed.exists())
        self.assertFalse(informed.filter(is_for_approver=True).exists())                       # no approve button
        self.assertEqual(self.decide_leave(self.w.director, leave).status_code, 200)
        leave.refresh_from_db()
        self.assertEqual(leave.status, REQ_APPROVED)                                            # nobody else waited for

    def test_nobody_approves_their_own_leave(self):
        leave = self.apply_leave(self.w.ho_hr)
        self.assertEqual(leave.l1_approver, self.w.ed)
        self.assertEqual(self.decide_leave(self.w.ho_hr, leave).status_code, 403)


class CorrectionFlowTests(_Flow):
    def submit_correction(self, employee):
        from apps.attendance.models import AttendanceCorrection

        day = timezone.localdate() - datetime.timedelta(days=1)
        response = self.as_user(employee).post(reverse('attendance-correction'), {
            'date': day.isoformat(), 'punch_type': 'IN', 'correct_in_time': '09:30',
            'reason': AttendanceCorrection.REASON_CHOICES[0][0], 'notes': 'Device was down',
        }, format='json')
        self.assertIn(response.status_code, (200, 201), response.json())
        return AttendanceCorrection.objects.get(employee=employee, date=day)

    def review(self, approver, correction):
        return self.as_user(approver).patch(reverse('hr-correction-review', args=[correction.pk]), {'action': 'approve'}, format='json')

    def test_regional_employee_branch_hr_then_head_office_hr(self):
        correction = self.submit_correction(self.w.blr_clerk)
        self.assertEqual(correction.l1_approver, self.w.branch_hr)
        self.assertEqual(self.review(self.w.ra1, correction).status_code, 403)
        self.assertEqual(self.review(self.w.branch_hr, correction).status_code, 200)
        correction.refresh_from_db()
        self.assertEqual(correction.status, correction.STATUS_L2_PENDING)
        self.assertEqual(self.review(self.w.ho_hr, correction).status_code, 200)
        correction.refresh_from_db()
        self.assertEqual(correction.status, correction.STATUS_APPROVED)

    def test_branch_hr_correction_goes_to_either_regional_admin_and_is_final(self):
        correction = self.submit_correction(self.w.branch_hr)
        self.assertIn(correction.l1_approver, (self.w.ra1, self.w.ra2))
        self.assertIsNone(correction.l2_approver)
        other = self.w.ra2 if correction.l1_approver == self.w.ra1 else self.w.ra1
        self.assertEqual(self.review(other, correction).status_code, 200)
        correction.refresh_from_db()
        self.assertEqual(correction.status, correction.STATUS_APPROVED)

    def test_site_worker_site_pm_then_head_office_hr(self):
        correction = self.submit_correction(self.w.site_worker)
        self.assertEqual(correction.l1_approver, self.w.ho_pm)
        self.assertIn(correction.l2_approver, (self.w.ho_hr, self.w.ho_hr_two))


class ExecutiveDirectorLeaveTests(_Flow):
    """Client rule: the ED's own leave needs nobody's approval; it is approved the moment it is applied."""

    def test_ed_leave_is_approved_on_submission_and_deducted(self):
        leave = self.apply_leave(self.w.ed)
        self.assertEqual(leave.status, REQ_APPROVED)
        self.assertIsNone(leave.l1_approver)
        self.assertIsNone(leave.l2_approver)
        balance = LeaveBalance.objects.get(employee=self.w.ed, leave_type='casual', year=2030)
        self.assertEqual(float(balance.used_days), 1.0)
        from apps.accounts.models import AuditLog
        self.assertTrue(AuditLog.objects.filter(action='leave_auto_approved', object_id=str(leave.pk)).exists())

    def test_ed_other_requests_and_other_people_still_need_approval(self):
        self.assertEqual(self.apply_leave(self.w.accountant).status, REQ_PENDING)

    def test_no_approval_level_is_refused_with_another_approving_level_or_outside_leave(self):
        from apps.accounts.serializers_approval_groups import ApprovalGroupLevelsSerializer

        auto, hr = {'level': 1, 'approver_kind': 'auto_approve'}, {'level': 2, 'approver_kind': 'hr'}
        self.assertFalse(ApprovalGroupLevelsSerializer(data={'workflow_type': 'leave', 'levels': [auto, hr]}).is_valid())
        self.assertFalse(ApprovalGroupLevelsSerializer(data={'workflow_type': 'wfh', 'levels': [auto]}).is_valid())
        informed = {**hr, 'is_inform_only': True}
        self.assertTrue(ApprovalGroupLevelsSerializer(data={'workflow_type': 'leave', 'levels': [auto, informed]}).is_valid())

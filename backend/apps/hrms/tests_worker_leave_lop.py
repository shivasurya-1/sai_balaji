"""Workers' leave is always loss of pay (Sai Balaji, 17 Dec 2026; LeaveRuleSettings.worker_leave_unpaid)."""
from __future__ import annotations

import datetime
from decimal import Decimal
from types import SimpleNamespace

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import ApprovalWorkflowRule
from apps.hrms.models import LeavePolicy, LeaveRequest
from apps.hrms.models_leave_rules import LeaveRuleSettings
from apps.hrms.services_leave_rules import is_worker, leave_is_unpaid
from apps.hrms.tests_leave_request_flow import _future_monday
from apps.payroll.engine.legacy import _approved_leave_lop_by_employee


class WorkerLeaveIsLossOfPayTests(TestCase):
    def setUp(self):
        cache.clear()
        ApprovalWorkflowRule.objects.update_or_create(
            workflow_type=ApprovalWorkflowRule.WORKFLOW_LEAVE,
            defaults={'l1_approver_kind': ApprovalWorkflowRule.APPROVER_REPORTING_MANAGER, 'l2_approver_kind': ApprovalWorkflowRule.APPROVER_HR},
        )
        LeavePolicy.objects.update_or_create(
            leave_type='casual',
            defaults={'leave_type_label': 'Casual Leave', 'annual_days': Decimal('12.0'), 'is_active': True, 'convert_to_lop': False,
                      'allow_negative_balance': False, 'minimum_notice_period': 0, 'allow_probation_leave': False},
        )
        self.hr = make_user('wl-hr@test.com', role=make_role('wl_hr', permission_codenames=['leave.approve', 'leave.view']), branch='Mulugu')
        self.pm = make_user('wl-pm@test.com', role=make_role('wl_pm', permission_codenames=['leave.approve'], can_manage_team=True), branch='Mulugu')
        # A worker still on probation, with no casual leave balance at all.
        self.worker = make_user('wl-w@test.com', role=make_role('wl_w'), branch='Mulugu', reporting_manager=self.pm,
                                employee_id='W1226001', employee_type='Worker', date_of_joining=datetime.date.today() - datetime.timedelta(days=30))
        self.worker.hr = self.hr
        self.worker.save(update_fields=['hr'])
        self.monday = _future_monday()

    def _as(self, user) -> APIClient:
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def _apply(self, days=2):
        end = self.monday + datetime.timedelta(days=days - 1)
        return self._as(self.worker).post(reverse('leave-request-list'), {
            'leave_type': 'casual', 'duration': 'full_day', 'start_date': self.monday.isoformat(), 'end_date': end.isoformat(),
            'reason': 'Family function',
        }, format='json')

    def test_worker_is_recognised_by_type_or_id(self):
        self.assertTrue(is_worker(self.worker))
        self.assertTrue(is_worker(SimpleNamespace(employee_type='', employee_id='W0126003')))
        self.assertFalse(is_worker(SimpleNamespace(employee_type='Permanent', employee_id='E0126003')))

    def test_worker_leave_is_lop_in_full_and_payroll_counts_it(self):
        created = self._apply(days=2)
        self.assertEqual(created.status_code, 201, created.data)
        leave = LeaveRequest.objects.get(pk=created.data['data']['id'])
        self.assertTrue(leave.is_lwp)
        self.assertEqual(leave.lop_days, leave.total_days)
        for approver in (self.pm, self.hr):
            response = self._as(approver).post(reverse('leave-request-approve', kwargs={'request_id': leave.pk}), {'action': 'approve'}, format='json')
            self.assertEqual(response.status_code, 200, response.data)
        leave.refresh_from_db()
        self.assertEqual(leave.status, 'approved')
        cycle = SimpleNamespace(cycle_start=self.monday - datetime.timedelta(days=5), cycle_end=self.monday + datetime.timedelta(days=20))
        lop = _approved_leave_lop_by_employee([self.worker.pk], cycle)
        self.assertEqual(lop[self.worker.pk], Decimal(leave.total_days))

    def test_switching_the_rule_off_puts_workers_back_on_normal_leave(self):
        rules = LeaveRuleSettings.current()
        rules.worker_leave_unpaid = False
        rules.save()
        self.assertFalse(leave_is_unpaid(self.worker, 'casual'))
        self.assertEqual(self._apply().status_code, 400)   # probation: no paid leave, and no balance

    def test_an_employee_is_not_affected(self):
        employee = make_user('wl-e@test.com', employee_id='E1226001', employee_type='Permanent')
        self.assertFalse(leave_is_unpaid(employee, 'casual'))

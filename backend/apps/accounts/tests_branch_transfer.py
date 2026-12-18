"""Branch transfer: Head Office HR only, dated history, the last-day-of-period payroll rule, reversal, future dates, salary."""
from __future__ import annotations

import datetime
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, User
from apps.accounts.models_branch_history import EmployeeBranchHistory
from apps.accounts.services_branch_transfer import (
    BranchTransferError, branch_on, paid_by_branch_q, sync_due_master_branches, transfer_branch,
)

TODAY = datetime.date.today()
MID_LAST_MONTH = (TODAY.replace(day=1) - datetime.timedelta(days=1)).replace(day=15)


def _period_end(day: datetime.date) -> datetime.date:
    return (day.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)


class BranchTransferTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from apps.branch.models import Branch, City, State

        state = State.objects.first() or State.objects.create(name='Test State', code='TST')
        city = City.objects.create(state=state, name='Transfer City')
        cls.hyd = Branch.objects.create(branch_code='T-HYD', branch_name='Transfer Hyderabad', address='x', state=state, city=city)
        cls.blr = Branch.objects.create(branch_code='T-BLR', branch_name='Transfer Bengaluru', address='x', state=state, city=city)
        cls.ho_hr = make_user('bt.hohr@example.com', employee_id='BTR001', role=make_role(
            'bt_ho_hr', permission_codenames=['employees.transfer_branch', 'employees.view'], data_scope='company'))
        cls.branch_hr = make_user('bt.bhr@example.com', employee_id='BTR002', role=make_role(
            'bt_branch_hr', permission_codenames=['employees.view', 'attendance.create'], data_scope='company'))

    def setUp(self):
        cache.clear()
        self.employee = make_user(f'bt.emp{User.objects.count()}@example.com', employee_id=f'BTE{User.objects.count():03d}',
                                  branch=self.hyd.branch_name, branch_fk=self.hyd, date_of_joining=datetime.date(2020, 1, 1))

    def _paid_by(self, branch, day) -> bool:
        return User.objects.filter(paid_by_branch_q(branch, day), pk=self.employee.pk).exists()

    def test_mid_period_transfer_is_paid_by_the_branch_held_on_the_last_day(self):
        transfer_branch(self.employee, self.blr, MID_LAST_MONTH, self.ho_hr)
        period_end = _period_end(MID_LAST_MONTH)
        self.assertTrue(self._paid_by(self.blr, period_end))
        self.assertFalse(self._paid_by(self.hyd, period_end))
        earlier_end = MID_LAST_MONTH.replace(day=1) - datetime.timedelta(days=1)       # the month before stays with the old branch
        self.assertTrue(self._paid_by(self.hyd, earlier_end))
        self.assertFalse(self._paid_by(self.blr, earlier_end))
        self.assertEqual(branch_on(self.employee, MID_LAST_MONTH - datetime.timedelta(days=1)), self.hyd)
        self.employee.refresh_from_db()
        self.assertEqual((self.employee.branch_fk, self.employee.branch), (self.blr, self.blr.branch_name))

    def test_history_is_kept(self):
        transfer_branch(self.employee, self.blr, MID_LAST_MONTH, self.ho_hr)
        rows = list(EmployeeBranchHistory.objects.filter(employee=self.employee).order_by('effective_from'))
        self.assertEqual([(row.branch, row.effective_from, row.effective_to) for row in rows], [
            (self.hyd, datetime.date(2020, 1, 1), MID_LAST_MONTH - datetime.timedelta(days=1)), (self.blr, MID_LAST_MONTH, None),
        ])
        self.assertTrue(AuditLog.objects.filter(action='branch_transfer', object_id=str(self.employee.pk)).exists())

    def test_only_head_office_hr_and_never_oneself(self):
        with self.assertRaises(BranchTransferError):
            transfer_branch(self.employee, self.blr, MID_LAST_MONTH, self.branch_hr)
        with self.assertRaises(BranchTransferError):
            transfer_branch(self.ho_hr, self.blr, MID_LAST_MONTH, self.ho_hr)
        client = APIClient()
        client.force_authenticate(user=self.branch_hr)
        response = client.post(reverse('employee-branch-transfer', args=[self.employee.employee_id]),
                               {'branch': self.blr.pk, 'effective_date': MID_LAST_MONTH.isoformat()}, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertFalse(EmployeeBranchHistory.objects.filter(employee=self.employee).exists())

    def test_endpoint_transfer_and_reversal(self):
        client = APIClient()
        client.force_authenticate(user=self.ho_hr)
        url = reverse('employee-branch-transfer', args=[self.employee.employee_id])
        made = client.post(url, {'branch': self.blr.pk, 'effective_date': MID_LAST_MONTH.isoformat(), 'reason': 'New project'}, format='json')
        self.assertEqual(made.status_code, 201, made.json())
        self.assertEqual(client.get(url).json()['data']['count'], 2)
        action_id = made.json()['data']['action_id']
        reverse_url = reverse('employee-branch-transfer-reverse', args=[self.employee.employee_id, action_id])
        self.assertEqual(client.post(reverse_url, {}, format='json').status_code, 400)                 # a reason is required
        undone = client.post(reverse_url, {'reason': 'Raised by mistake'}, format='json')
        self.assertEqual(undone.status_code, 200, undone.json())
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.branch_fk, self.hyd)
        self.assertTrue(self._paid_by(self.hyd, _period_end(MID_LAST_MONTH)))
        self.assertEqual(list(EmployeeBranchHistory.objects.filter(employee=self.employee).values_list('effective_to', flat=True)), [None])

    def test_a_future_transfer_moves_the_master_branch_on_its_day(self):
        start = TODAY + datetime.timedelta(days=10)
        transfer_branch(self.employee, self.blr, start, self.ho_hr)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.branch_fk, self.hyd)                                      # not yet
        self.assertEqual(branch_on(self.employee, TODAY), self.hyd)
        self.assertEqual(sync_due_master_branches(start), 1)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.branch_fk, self.blr)

    def test_the_same_branch_or_an_earlier_date_is_refused(self):
        with self.assertRaises(BranchTransferError):
            transfer_branch(self.employee, self.hyd, MID_LAST_MONTH, self.ho_hr)
        transfer_branch(self.employee, self.blr, MID_LAST_MONTH, self.ho_hr)
        with self.assertRaises(BranchTransferError):
            transfer_branch(self.employee, self.hyd, MID_LAST_MONTH - datetime.timedelta(days=3), self.ho_hr)

    def test_optional_salary_change_is_dated_and_undone_on_reversal(self):
        from apps.accounts.services_actions import reverse_employment_action
        from apps.payroll.models import EmployeeSalaryConfig

        old = EmployeeSalaryConfig.objects.create(employee=self.employee, annual_ctc=Decimal('300000'),
                                                  effective_from=datetime.date(2020, 1, 1), is_active=True)
        action = transfer_branch(self.employee, self.blr, MID_LAST_MONTH, self.ho_hr, annual_ctc=Decimal('360000'))
        new = EmployeeSalaryConfig.objects.get(employee=self.employee, is_active=True)
        self.assertEqual((new.annual_ctc, new.effective_from), (Decimal('360000'), MID_LAST_MONTH))
        reverse_employment_action(action, reason='Wrong amount', created_by=self.ho_hr)
        self.assertEqual(EmployeeSalaryConfig.objects.get(employee=self.employee, is_active=True).pk, old.pk)

"""Team calendar is hidden from employees, and only Head Office HR (holidays.manage) or an admin may change holidays."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.tests_employee_scope import make_branch
from apps.hrms.models import DURATION_FULL, REQ_APPROVED, Holiday, LeaveRequest
from apps.hrms.views.leave_shared import _calendar_scope_filter


def _approved_leave(employee) -> LeaveRequest:
    return LeaveRequest.objects.create(
        employee=employee, leave_type='casual', duration=DURATION_FULL,
        start_date=date(2026, 5, 4), end_date=date(2026, 5, 4), total_days=Decimal('1'),
        reason='test', status=REQ_APPROVED,
    )


class TeamCalendarScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hyd = make_branch('CAL-HYD', 'Calendar Hyderabad')
        cls.vzg = make_branch('CAL-VZG', 'Calendar Vizag')
        cls.employee = make_user('cal_emp@test.com', employee_id='CAL001', branch='Calendar Hyderabad')
        cls.colleague = make_user('cal_col@test.com', employee_id='CAL002', branch='Calendar Hyderabad')
        cls.far_away = make_user('cal_far@test.com', employee_id='CAL003', branch='Calendar Vizag')
        approver = make_role('cal_approver', permission_codenames=['leave.approve'])
        cls.branch_approver = make_user('cal_appr@test.com', role=approver, employee_id='CAL004', branch='Calendar Hyderabad')
        cls.no_branch_approver = make_user('cal_nob@test.com', role=approver, employee_id='CAL005', branch='')
        for person in (cls.employee, cls.colleague, cls.far_away, cls.no_branch_approver):
            _approved_leave(person)

    def _visible(self, user) -> set:
        return set(LeaveRequest.objects.filter(_calendar_scope_filter(user)).values_list('employee_id', flat=True))

    def test_employee_sees_only_own_leave(self):
        self.assertEqual(self._visible(self.employee), {self.employee.id})

    def test_branch_approver_sees_own_branch_only(self):
        self.assertEqual(self._visible(self.branch_approver), {self.employee.id, self.colleague.id})

    def test_approver_without_branch_no_longer_sees_whole_company(self):
        self.assertEqual(self._visible(self.no_branch_approver), {self.no_branch_approver.id})


class HolidayEditPermissionTests(TestCase):
    PAYLOAD = {'name': 'Test Holiday', 'date': '2026-12-25', 'holiday_type': 'company'}

    @classmethod
    def setUpTestData(cls):
        cls.manager = make_user('hol_mgr@test.com', role=make_role('hol_mgr', permission_codenames=['leave.approve']), employee_id='HOL001')
        cls.ho_hr = make_user('hol_hr@test.com', role=make_role('hol_hr', permission_codenames=['holidays.manage']), employee_id='HOL002')
        cls.holiday = Holiday.objects.create(name='Existing', date=date(2026, 8, 15), holiday_type='national')

    def _client(self, user) -> APIClient:
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_leave_approver_can_no_longer_change_holidays(self):
        client = self._client(self.manager)
        self.assertEqual(client.post('/api/leave/holidays/', self.PAYLOAD, format='json').status_code, 403)
        self.assertEqual(client.patch(f'/api/leave/holidays/{self.holiday.id}/', {'name': 'X'}, format='json').status_code, 403)
        self.assertEqual(client.delete(f'/api/leave/holidays/{self.holiday.id}/').status_code, 403)
        self.assertTrue(Holiday.objects.filter(id=self.holiday.id, name='Existing').exists())

    def test_leave_approver_can_still_view_holidays(self):
        self.assertEqual(self._client(self.manager).get('/api/leave/holidays/').status_code, 200)

    def test_holidays_manage_can_create(self):
        response = self._client(self.ho_hr).post('/api/leave/holidays/', self.PAYLOAD, format='json')
        self.assertEqual(response.status_code, 201, response.content)

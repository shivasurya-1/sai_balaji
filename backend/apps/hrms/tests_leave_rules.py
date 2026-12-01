"""Company leave and attendance rules (LeaveRuleSettings): probation, leave year, extra CL, emergency cap, state holidays,
the Sunday full-day window and biometric retention."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.attendance.models import AttendanceRecord
from apps.attendance.services_attendance import AttendanceProcessorService
from apps.branch.models import Branch, City, State
from apps.hrms.models import Holiday, LeaveBalance, LeaveRequest
from apps.hrms.models_leave_rules import ExtraLeaveCredit, LeaveRuleSettings
from apps.hrms.services_leave_rules import (
    credit_extra_casual_leave, emergency_leave_refusal, extra_cl_days, leave_year_bounds, leave_year_for, on_probation,
    probation_end,
)
from core.cache_service import holidays_for_branch_q

_count = [0]


def _person(**extra):
    _count[0] += 1
    return make_user(f'rules{_count[0]}@example.com', employee_id=f'LR{_count[0]:04d}', **extra)


class RuleHelperTests(TestCase):
    def test_probation_is_200_days_by_default(self):
        employee = SimpleNamespace(date_of_joining=date(2026, 1, 1))
        self.assertEqual(probation_end(employee), date(2026, 7, 19))     # day 200
        self.assertTrue(on_probation(employee, date(2026, 7, 19)))
        self.assertFalse(on_probation(employee, date(2026, 7, 20)))

    def test_leave_year_follows_the_setting(self):
        rules = LeaveRuleSettings.current()
        self.assertEqual(leave_year_for(date(2027, 2, 10), rules), 2027)
        rules.leave_year_start_month = 4
        rules.save()
        self.assertEqual(leave_year_for(date(2027, 2, 10), rules), 2026)
        self.assertEqual(leave_year_bounds(2026, rules), (date(2026, 4, 1), date(2027, 3, 31)))

    def test_extra_cl_slabs_from_the_requirements(self):
        rules = LeaveRuleSettings.current()
        self.assertEqual(extra_cl_days(Decimal('26'), rules), Decimal('2'))
        self.assertEqual(extra_cl_days(Decimal('21'), rules), Decimal('2'))
        self.assertEqual(extra_cl_days(Decimal('20.5'), rules), Decimal('0'))   # between slabs: nothing
        self.assertEqual(extra_cl_days(Decimal('15'), rules), Decimal('1'))
        self.assertEqual(extra_cl_days(Decimal('14'), rules), Decimal('0'))
        self.assertEqual(extra_cl_days(Decimal('30'), rules), Decimal('2'))     # counted out of 26


class ExtraCasualLeaveTests(TestCase):
    def test_confirmed_employee_gets_extra_cl_once_and_probationer_none(self):
        confirmed = _person(date_of_joining=date(2024, 1, 1))
        probationer = _person(date_of_joining=date(2026, 9, 1))
        start, end = date(2026, 9, 21), date(2026, 10, 20)
        for offset in range(22):
            day = start + timedelta(days=offset)
            AttendanceRecord.objects.create(employee=confirmed, date=day, status='present')
            AttendanceRecord.objects.create(employee=probationer, date=day, status='present')
        credit_extra_casual_leave(start, end)
        credit_extra_casual_leave(start, end)            # again: no double credit
        self.assertEqual(LeaveBalance.objects.get(employee=confirmed, leave_type='casual', year=2026).total_days, Decimal('2'))
        self.assertFalse(ExtraLeaveCredit.objects.filter(employee=probationer).exists())


class EmergencyLeaveTests(TestCase):
    def test_capped_per_month_and_only_from_casual_leave(self):
        employee = _person()
        start = date(2026, 11, 3)
        self.assertIsNone(emergency_leave_refusal(employee, start, 'casual'))
        self.assertIn('casual leave', emergency_leave_refusal(employee, start, 'sick'))
        for day in (3, 10):
            LeaveRequest.objects.create(employee=employee, leave_type='casual', start_date=date(2026, 11, day),
                                        end_date=date(2026, 11, day), total_days=1, reason='x', status='approved', is_emergency=True)
        self.assertIn('Only 2 emergency leaves', emergency_leave_refusal(employee, date(2026, 11, 20), 'casual'))
        self.assertIsNone(emergency_leave_refusal(employee, date(2026, 12, 1), 'casual'))


class StateHolidayTests(TestCase):
    def test_state_holiday_applies_to_every_branch_in_that_state_only(self):
        telangana = State.objects.create(name='Telangana Test', code='TT')
        karnataka = State.objects.create(name='Karnataka Test', code='KT')
        hyd = Branch.objects.create(branch_code='HYDT', branch_name='Hyd Test', address='x', state=telangana,
                                    city=City.objects.create(name='Hyd', state=telangana))
        blr = Branch.objects.create(branch_code='BLRT', branch_name='Blr Test', address='x', state=karnataka,
                                    city=City.objects.create(name='Blr', state=karnataka))
        Holiday.objects.create(name='Telangana Formation Day', date=date(2026, 6, 2), state=telangana)
        Holiday.objects.create(name='Republic Day', date=date(2026, 1, 26))
        names = lambda branch: set(Holiday.objects.filter(holidays_for_branch_q(branch.branch_name)).values_list('name', flat=True))
        # Other company-wide holidays may already exist in the database; check only the two made here.
        self.assertTrue({'Telangana Formation Day', 'Republic Day'} <= names(hyd))
        self.assertIn('Republic Day', names(blr))
        self.assertNotIn('Telangana Formation Day', names(blr))


class SundayWindowTests(TestCase):
    def _pairs(self, day, start, end):
        tz = timezone.get_current_timezone()
        return [(timezone.make_aware(datetime.combine(day, start), tz), timezone.make_aware(datetime.combine(day, end), tz))]

    def test_sunday_nine_to_one_is_a_full_day(self):
        sunday = date(2026, 11, 29)
        half = {'status': AttendanceRecord.STATUS_HALF_DAY, 'is_late': False, 'is_early_exit': True, 'short_minutes': 240, 'note': ''}
        full = AttendanceProcessorService._apply_sunday_window(dict(half), self._pairs(sunday, time(9, 0), time(13, 5)), sunday, None)
        self.assertEqual(full['status'], AttendanceRecord.STATUS_PRESENT)
        partial = AttendanceProcessorService._apply_sunday_window(dict(half), self._pairs(sunday, time(10, 0), time(13, 0)), sunday, None)
        self.assertEqual(partial['status'], AttendanceRecord.STATUS_HALF_DAY)
        monday = sunday + timedelta(days=1)
        weekday = AttendanceProcessorService._apply_sunday_window(dict(half), self._pairs(monday, time(9, 0), time(13, 0)), monday, None)
        self.assertEqual(weekday['status'], AttendanceRecord.STATUS_HALF_DAY)


class LeaveRulesApiTests(TestCase):
    def test_head_office_hr_can_change_rules_and_employees_cannot(self):
        hr = _person(role=make_role('rules_hr', permission_codenames=['leave_rules.manage']))
        staff = _person(role=make_role('rules_staff', permission_codenames=['leave.view']))
        client = APIClient()
        client.force_authenticate(hr)
        saved = client.put('/api/leave/rules/', {'probation_days': 180, 'leave_year_start_month': 4,
                                                 'extra_cl_slabs': [{'min_present': 20, 'max_present': 26, 'days': 2}]}, format='json')
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertEqual(LeaveRuleSettings.current().probation_days, 180)
        overlapping = client.put('/api/leave/rules/', {'extra_cl_slabs': [{'min_present': 10, 'max_present': 20, 'days': 1},
                                                                          {'min_present': 15, 'max_present': 26, 'days': 2}]}, format='json')
        self.assertEqual(overlapping.status_code, 400)
        client.force_authenticate(staff)
        self.assertEqual(client.put('/api/leave/rules/', {'probation_days': 1}, format='json').status_code, 403)
        self.assertEqual(client.get('/api/leave/rules/').json()['data']['can_edit'], False)

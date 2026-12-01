"""Comp off: an admin grant reaches the balance, taking comp-off leave uses it up (and stays used), and expiry takes back
only what is unused."""
from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.hrms.models import LeaveBalance, LeaveRequest
from apps.hrms.services_comp_off import expire_comp_off_lots, grant_comp_off
from apps.hrms.views.leave_shared import _deduct_balance_safe

_count = [0]


def _person(**extra):
    _count[0] += 1
    return make_user(f'compoff{_count[0]}@example.com', employee_id=f'CO{_count[0]:04d}', **extra)


class CompOffBalanceTests(TestCase):
    def setUp(self):
        self.employee = _person()

    def _balance(self, year=2026):
        return LeaveBalance.objects.get(employee=self.employee, leave_type='comp_off', year=year)

    def test_grant_reaches_the_balance_and_use_stays_used(self):
        grant_comp_off(self.employee, work_date=date(2026, 11, 1), is_full_day=True)
        grant_comp_off(self.employee, work_date=date(2026, 11, 8), hours_worked=4)
        self.assertEqual(self._balance().total_days, Decimal('1.5'))
        leave = LeaveRequest.objects.create(employee=self.employee, leave_type='comp_off', start_date=date(2026, 11, 20),
                                            end_date=date(2026, 11, 20), total_days=1, reason='x')
        self.assertIsNone(_deduct_balance_safe(leave))
        self.assertEqual(self._balance().used_days, Decimal('1'))
        grant_comp_off(self.employee, work_date=date(2026, 11, 15), is_full_day=True)   # recomputes from the ledger
        balance = self._balance()
        self.assertEqual((balance.total_days, balance.used_days), (Decimal('2.5'), Decimal('1')))

    def test_expiry_takes_back_only_the_unused_part(self):
        grant_comp_off(self.employee, work_date=date(2026, 1, 1), is_full_day=True, expiry_days=10)
        grant_comp_off(self.employee, work_date=date(2026, 1, 2), is_full_day=True, expiry_days=10)
        leave = LeaveRequest.objects.create(employee=self.employee, leave_type='comp_off', start_date=date(2026, 1, 5),
                                            end_date=date(2026, 1, 5), total_days=1, reason='x')
        _deduct_balance_safe(leave)
        result = expire_comp_off_lots(as_of=date(2026, 2, 1))
        self.assertEqual(result['expired_days'], 1.0)          # the first lot was used; only the second expires
        balance = self._balance()
        self.assertEqual(balance.total_days - balance.used_days, Decimal('0'))


class CompOffGrantApiTests(TestCase):
    def test_head_office_hr_grants_and_employees_cannot(self):
        hr = _person(is_superuser=True)
        staff = _person(role=make_role('compoff_staff', permission_codenames=['leave.view']))
        target = _person()
        client = APIClient()
        client.force_authenticate(hr)
        made = client.post('/api/leave/comp-off/', {'employee_code': target.employee_id, 'work_date': '2026-11-29', 'days': '1',
                                                    'reason': 'Worked the Sunday pour'}, format='json')
        self.assertEqual(made.status_code, 201, made.content)
        self.assertEqual(LeaveBalance.objects.get(employee=target, leave_type='comp_off', year=2026).total_days, Decimal('1'))
        listing = client.get('/api/leave/comp-off/').json()['data']['results']
        self.assertEqual(listing[0]['status'], 'available')
        self.assertEqual(client.post('/api/leave/comp-off/', {'employee_code': target.employee_id, 'work_date': '2026-11-29',
                                                              'days': '2', 'reason': 'x'}, format='json').status_code, 400)
        client.force_authenticate(staff)
        self.assertEqual(client.post('/api/leave/comp-off/', {'employee_code': target.employee_id, 'work_date': '2026-11-29',
                                                              'days': '1', 'reason': 'x'}, format='json').status_code, 403)

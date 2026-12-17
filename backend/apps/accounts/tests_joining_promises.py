"""Promises made at joining: typed on the Hire form, created on hire, seen only by HR in scope, reminded once before they are due."""
from __future__ import annotations

import datetime

from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, JoiningPromise, User
from apps.accounts.services_joining_promise_reminders import send_reminders
from apps.accounts.services_joining_promises import JoiningPromiseError, clean_promise, due_date_for, record_promise
from apps.accounts.tests_hire_wizard import HireWizardTestCase
from apps.notifications.models import Notification

PAY_RISE = {'kind': 'pay_rise', 'details': 'Raise to 30,000 a month', 'months': '6'}


def _in_days(days: int) -> datetime.date:
    return timezone.localdate() + datetime.timedelta(days=days)


class HiringWithPromisesTests(HireWizardTestCase):
    def _ready(self, promises):
        action = self._set_employment_type(self._create_draft())
        self._upload_all_required_docs(action)
        response = self._patch(action, {**self._valid_full_draft(), 'joining_promises': promises})
        self.assertEqual(response.status_code, 200, response.data)
        return action

    def test_promises_are_created_with_the_employee_and_blank_cards_are_not(self):
        action = self._ready([{'id': 'a', **PAY_RISE}, {'id': 'b', 'kind': '', 'details': ' ', 'months': ''}])
        response = self._complete(action)
        self.assertEqual(response.status_code, 201, response.data)
        promise = JoiningPromise.objects.get()
        self.assertEqual(promise.employee.email, 'arjun.mehta@test.com')
        self.assertEqual(promise.due_date, due_date_for(action.effective_from, 6))
        self.assertEqual((promise.details, promise.created_by), (PAY_RISE['details'], self.hr_user))

    def test_a_half_filled_promise_stops_the_hire_and_is_named(self):
        response = self._complete(self._ready([{'id': 'a', 'kind': 'pay_rise', 'details': 'Raise', 'months': ''}]))
        self.assertEqual(response.status_code, 400)
        self.assertIn('how many months', response.data['message'])
        self.assertFalse(User.objects.filter(email='arjun.mehta@test.com').exists())


class JoiningPromiseTestCase(TestCase):
    def setUp(self):
        role = make_role('promise_hr', permission_codenames=['employees.edit'])
        plain = make_role('promise_plain')
        self.hr = make_user('hr-a@test.com', role=role, branch='Branch A', employee_id='HR-A')
        self.other_hr = make_user('hr-b@test.com', role=role, branch='Branch B', employee_id='HR-B')
        self.employee = make_user('worker@test.com', role=plain, branch='Branch A', employee_id='EMP-1')
        self.employee.date_of_joining = datetime.date(2026, 1, 15)
        self.employee.save()
        self.url = reverse('joining-promise-list')

    def _client(self, user) -> APIClient:
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def _promise(self, due_in_days: int, employee=None) -> JoiningPromise:
        promise = record_promise(employee or self.employee, PAY_RISE, self.hr)
        promise.due_date, promise.is_date_moved = _in_days(due_in_days), True
        promise.save()
        return promise

    def _decide(self, promise, user=None, **body):
        return self._client(user or self.hr).post(reverse('joining-promise-decision', args=[promise.pk]), body, format='json')


class JoiningPromiseRulesTests(JoiningPromiseTestCase):
    def test_bad_values_are_refused(self):
        for change in ({'kind': 'x'}, {'details': ' '}, {'details': 'a' * 301}, {'months': '0'}, {'months': '61'}, {'months': '1.5'}, {'months': '-6'}, {'months': ''}):
            with self.subTest(change), self.assertRaises(JoiningPromiseError):
                clean_promise({**PAY_RISE, **change})

    def test_a_short_month_ends_on_its_last_day(self):
        self.assertEqual(due_date_for(datetime.date(2026, 8, 31), 6), datetime.date(2027, 2, 28))

    def test_what_was_promised_is_encrypted_and_kept_out_of_the_audit_log(self):
        promise = record_promise(self.employee, PAY_RISE, self.hr)
        with connection.cursor() as cursor:
            cursor.execute('SELECT details FROM employee_joining_promises WHERE id = %s', [promise.pk])
            self.assertNotIn('30,000', cursor.fetchone()[0])
        entry = AuditLog.objects.get(object_id=str(promise.pk))
        self.assertNotIn('30,000', str(entry.changes))
        self.assertFalse(AuditLog.objects.filter(object_id=str(self.employee.pk), action__startswith='joining_promise').exists())


class JoiningPromiseAccessTests(JoiningPromiseTestCase):
    def test_hr_sees_only_employees_in_their_scope(self):
        self._promise(5)
        self.assertEqual(self._client(self.hr).get(self.url).data['data']['count'], 1)
        self.assertEqual(self._client(self.other_hr).get(self.url).data['data']['count'], 0)

    def test_an_employee_cannot_read_or_decide(self):
        promise = self._promise(5)
        self.assertEqual(self._client(self.employee).get(self.url).status_code, 403)
        self.assertEqual(self._decide(promise, self.employee, decision='kept').status_code, 403)

    def test_hr_cannot_see_or_close_a_promise_made_to_themselves(self):
        self.hr.date_of_joining = datetime.date(2026, 1, 1)
        self.hr.save()
        promise = self._promise(5, employee=self.hr)
        self.assertEqual(self._client(self.hr).get(self.url).data['data']['count'], 0)
        self.assertEqual(self._decide(promise, decision='kept').status_code, 404)

    def test_another_branch_cannot_record_or_decide(self):
        promise = self._promise(5)
        self.assertEqual(self._decide(promise, self.other_hr, decision='kept').status_code, 404)
        response = self._client(self.other_hr).post(self.url, {'employee': 'EMP-1', **PAY_RISE}, format='json')
        self.assertEqual(response.status_code, 404)

    def test_recording_for_someone_already_hired(self):
        response = self._client(self.hr).post(self.url, {'employee': 'EMP-1', **PAY_RISE}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['data']['due_date'], '2026-07-15')


class JoiningPromiseDecisionTests(JoiningPromiseTestCase):
    def test_list_shows_due_and_overdue_but_not_later_ones(self):
        for days in (-3, 10, 11):
            self._promise(days)
        data = self._client(self.hr).get(self.url).data['data']
        self.assertEqual([row['days_left'] for row in data['results']], [-3, 10])
        self.assertEqual(data['counts'], {'open': 3, 'due': 2, 'overdue': 1})

    def test_done_closes_it_once(self):
        promise = self._promise(5)
        self.assertEqual(self._decide(promise, decision='kept', note='Raised from July').status_code, 200)
        promise.refresh_from_db()
        self.assertEqual((promise.status, promise.closed_by, promise.note), ('kept', self.hr, 'Raised from July'))
        self.assertEqual(self._decide(promise, decision='dropped', note='x').status_code, 400)

    def test_not_going_ahead_needs_a_reason(self):
        self.assertEqual(self._decide(self._promise(5), decision='dropped').status_code, 400)

    def test_moving_needs_a_later_date_and_asks_for_new_reminders(self):
        promise = self._promise(5)
        send_reminders()
        self.assertEqual(self._decide(promise, decision='moved').status_code, 400)
        self.assertEqual(self._decide(promise, decision='moved', due_date=_in_days(0).isoformat()).status_code, 400)
        self.assertEqual(self._decide(promise, decision='moved', due_date=_in_days(40).isoformat()).status_code, 200)
        promise.refresh_from_db()
        self.assertEqual((promise.due_date, promise.early_reminder_on, promise.status), (_in_days(40), None, 'open'))


class JoiningPromiseReminderTests(JoiningPromiseTestCase):
    def _told(self, user) -> int:
        return Notification.objects.filter(user=user, reference_id='joining-promises').count()

    def test_reminded_ten_days_before_and_on_the_day_once_each(self):
        self._promise(11)
        send_reminders()
        self.assertEqual(self._told(self.hr), 0)
        for day, expected in ((1, 1), (2, 1), (11, 2), (12, 2)):
            send_reminders(_in_days(day))
            self.assertEqual(self._told(self.hr), expected, f'day {day}')

    def test_only_hr_in_scope_and_admins_are_told_and_the_amount_is_not_in_the_notice(self):
        admin = User.objects.create_superuser(email='admin@test.com', password='TestPass123!', full_name='Admin')
        self._promise(3)
        send_reminders()
        self.assertEqual([self._told(user) for user in (self.hr, admin, self.other_hr, self.employee)], [1, 1, 0, 0])
        self.assertNotIn('30,000', Notification.objects.filter(user=self.hr).latest('created_at').message)

    def test_closed_promises_and_people_who_left_are_not_reminded(self):
        self._decide(self._promise(3), decision='kept')
        self._promise(3)
        self.employee.is_active = False
        self.employee.save()
        send_reminders()
        self.assertEqual(self._told(self.hr), 0)

    def test_a_corrected_joining_date_moves_the_due_date_unless_hr_set_it(self):
        follows = record_promise(self.employee, PAY_RISE, self.hr)
        by_hand = self._promise(100)
        self.employee.date_of_joining = datetime.date(2026, 2, 15)
        self.employee.save()
        send_reminders(datetime.date(2026, 3, 1))
        follows.refresh_from_db()
        by_hand.refresh_from_db()
        self.assertEqual(follows.due_date, datetime.date(2026, 8, 15))
        self.assertEqual(by_hand.due_date, _in_days(100))

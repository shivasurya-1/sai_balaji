"""Probation ends automatically (Sai Balaji, 17 Dec 2026): the daily job confirms, audits and tells Head Office HR; the
manual Confirmation actions are gone while LeaveRuleSettings.auto_confirm_after_probation is on."""
from __future__ import annotations

from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, User
from apps.hrms.models_leave_rules import LeaveRuleSettings
from apps.hrms.services_probation_confirm import AUDIT_ACTION, confirm_after_probation
from apps.notifications.models import Notification

TODAY = date(2026, 12, 17)


def _probationer(email, employee_id, joined):
    return make_user(email, employee_id=employee_id, date_of_joining=joined, employment_status=User.EMPLOYMENT_STATUS_PROBATION,
                     branch='Head Office')


class AutoConfirmTests(TestCase):
    def setUp(self):
        self.ho_hr = make_user('ho-hr@test.com', employee_id='HOHR1', branch='Head Office',
                               employment_status=User.EMPLOYMENT_STATUS_CONFIRMED,
                               role=make_role('pc_ho_hr', permission_codenames=['leave_rules.manage', 'settings.edit', 'employees.confirm']))
        self.past = _probationer('pc-past@test.com', 'PC001', TODAY - timedelta(days=400))        # long past 200 days
        self.ended_yesterday = _probationer('pc-yday@test.com', 'PC002', TODAY - timedelta(days=200))
        self.still_on = _probationer('pc-on@test.com', 'PC003', TODAY - timedelta(days=199))      # today is day 200

    def test_confirms_everyone_past_probation_once_with_audit_and_notice(self):
        self.assertEqual(confirm_after_probation(TODAY), {'confirmed': 2})
        for person in (self.past, self.ended_yesterday):
            person.refresh_from_db()
            self.assertEqual(person.employment_status, User.EMPLOYMENT_STATUS_CONFIRMED)
        self.ended_yesterday.refresh_from_db()
        self.assertEqual(self.ended_yesterday.confirmation_date, TODAY)
        self.still_on.refresh_from_db()
        self.assertEqual(self.still_on.employment_status, User.EMPLOYMENT_STATUS_PROBATION)

        log = AuditLog.objects.get(action=AUDIT_ACTION, object_id=str(self.past.pk))
        self.assertIsNone(log.user)
        self.assertEqual(log.changes['actor'], 'system')
        self.assertEqual(Notification.objects.filter(user=self.ho_hr, notification_type='employee_confirmed').count(), 1)

        self.assertEqual(confirm_after_probation(TODAY), {'confirmed': 0})   # idempotent
        self.assertEqual(AuditLog.objects.filter(action=AUDIT_ACTION).count(), 2)

    def test_extended_probation_waits_for_the_new_end(self):
        self.past.probation_end_override = TODAY + timedelta(days=10)
        self.past.save(update_fields=['probation_end_override'])
        confirm_after_probation(TODAY)
        self.past.refresh_from_db()
        self.assertEqual(self.past.employment_status, User.EMPLOYMENT_STATUS_PROBATION)

    def test_switched_off_confirms_nobody(self):
        rules = LeaveRuleSettings.current()
        rules.auto_confirm_after_probation = False
        rules.save()
        self.assertEqual(confirm_after_probation(TODAY)['confirmed'], 0)


class ManualConfirmationGoneTests(TestCase):
    def setUp(self):
        self.hr = make_user('mc-hr@test.com', employee_id='MCHR1', is_superuser=True)
        self.employee = _probationer('mc-emp@test.com', 'MC001', date(2026, 11, 1))
        self.client = APIClient()
        self.client.force_authenticate(self.hr)

    def test_confirm_endpoint_refuses(self):
        response = self.client.post(reverse('employee-confirm', args=['MC001']), {}, format='json')
        self.assertEqual(response.status_code, 403)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.employment_status, User.EMPLOYMENT_STATUS_PROBATION)

    def test_confirmation_action_request_refused(self):
        from apps.accounts.models_personnel_action import PersonnelActionRequest as PAR
        from apps.accounts.services_personnel_actions import ActionRequestError, _clean_payload
        with self.assertRaises(ActionRequestError):
            _clean_payload(PAR.TYPE_CONFIRMATION, {}, self.employee)

    def test_confirm_endpoint_works_again_when_automatic_confirmation_is_off(self):
        rules = LeaveRuleSettings.current()
        rules.auto_confirm_after_probation = False
        rules.save()
        response = self.client.post(reverse('employee-confirm', args=['MC001']), {}, format='json')
        self.assertEqual(response.status_code, 200, response.content)

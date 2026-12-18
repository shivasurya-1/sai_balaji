"""The payroll run's Approval step in "HR only" mode (owner, Dec 2026): Admin or HR reviews the run's attendance on the existing
attendance-summary / attendance-daily screens, which now carry the payslip's own LOP / paid-day figures, corrects days through the
HR attendance editor (records/ endpoints, reason required, audited) and submits through approve-attendance. Synthetic data only."""
from __future__ import annotations

import datetime
from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, User
from apps.attendance.models import AttendanceAuditLog, AttendanceLateMarkRules, AttendanceRecord
from apps.attendance.services import DEFAULT_SETTINGS, AttendanceSettingsService
from apps.hrms.models import REQ_APPROVED, LeaveRequest
from apps.payroll.engine.legacy import process_payroll_cycle
from apps.payroll.models import (
    EmployeePayslip, EmployeeSalaryConfig, ManagerAttendanceApproval, PayrollCycle, PayrollSettings, SalaryComponent,
    SalaryStructure,
)
from apps.payroll.tests_attendance_approval_hr_bypass import _make_branch

START, END = datetime.date(2025, 11, 1), datetime.date(2025, 11, 30)
PAYROLL_RIGHTS = ['payroll.view', 'payroll.create', 'payroll.edit', 'attendance.view', 'attendance.create']


def _day(n: int) -> datetime.date:
    return datetime.date(2025, 11, n)


class AttendanceReviewTests(TestCase):
    def setUp(self):
        PayrollSettings.objects.update_or_create(pk=1, defaults={
            'approval_levels': PayrollSettings.APPROVAL_HR, 'pay_day_basis': PayrollSettings.DAY_BASIS_CALENDAR,
        })
        self.branch = _make_branch('ATTREV1', 'Review Branch')
        other_branch = _make_branch('ATTREV2', 'Other Review Branch')
        self.hr = make_user('review-hr@example.com', role=make_role('review_hr', permission_codenames=PAYROLL_RIGHTS),
                            branch=self.branch.branch_name, full_name='Review HR')
        self.admin = make_user('review-admin@example.com', is_superuser=True, full_name='Review Admin')
        self.branch_hr_no_payroll = make_user(
            'review-branch-hr@example.com', branch=self.branch.branch_name,
            role=make_role('review_branch_hr', permission_codenames=['payroll.view', 'attendance.view', 'attendance.create']))
        self.other_hr = make_user('review-other-hr@example.com', branch=other_branch.branch_name,
                                  role=make_role('review_other_hr', permission_codenames=PAYROLL_RIGHTS))
        self.employee = make_user(
            'review-employee@example.com', role=make_role('review_employee'), employee_id='REV0001', full_name='Asha Review',
            branch=self.branch.branch_name, onboarding_status=User.ONBOARDING_COMPLETE, date_of_joining=datetime.date(2025, 1, 1),
        )
        self.client = APIClient()
        response = self._as(self.hr).post(reverse('payroll-cycle-list'), {
            'cycle_start': str(START), 'cycle_end': str(END), 'pay_date': '2025-12-01'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.cycle = PayrollCycle.objects.get(pk=response.data['data']['id'])
        self._attendance()

    def _attendance(self):
        settings_obj = AttendanceSettingsService._create(DEFAULT_SETTINGS, self.hr)
        AttendanceLateMarkRules.objects.filter(settings=settings_obj).update(
            late_marks_per_lop=3, lop_deduction_unit=AttendanceLateMarkRules.LOP_UNIT_FULL_DAY)
        statuses = {3: 'absent', 4: 'absent', 5: 'half_day', 6: 'late', 7: 'late', 10: 'late', 11: 'present'}
        for day, status in statuses.items():
            AttendanceRecord.objects.create(employee=self.employee, date=_day(day), status=status)
        LeaveRequest.objects.create(
            employee=self.employee, leave_type='lwp', duration='full_day', start_date=_day(12), end_date=_day(12),
            total_days=Decimal('1'), lop_days=Decimal('0'), reason='Synthetic', status=REQ_APPROVED, is_lwp=True,
        )

    def _as(self, user):
        self.client.force_authenticate(user=user)
        return self.client

    def _summary(self, user=None):
        return self._as(user or self.hr).get(reverse('payroll-attendance-summary', kwargs={'pk': self.cycle.pk}))

    def _row(self, user=None) -> dict:
        response = self._summary(user)
        self.assertEqual(response.status_code, 200, response.data)
        rows = [r for r in response.data['data']['employees'] if r['employee_id'] == 'REV0001']
        self.assertEqual(len(rows), 1)
        return rows[0]

    def _edit(self, day: int, status: str, reason: str = 'Biometric missed the punch', user=None):
        record = AttendanceRecord.objects.get(employee=self.employee, date=_day(day))
        return self._as(user or self.hr).patch(f'/api/attendance/records/{record.pk}/', {'status': status, 'reason': reason}, format='json')

    def _submit(self, user=None):
        return self._as(user or self.hr).post(reverse('payroll-approve-attendance', kwargs={'pk': self.cycle.pk}), {'level': 'HR'}, format='json')

    def _process(self) -> EmployeePayslip:
        call_command('seed_statutory_schemes')
        call_command('seed_tax_year_config')
        structure = SalaryStructure.objects.create(name='Review Structure')
        SalaryComponent.objects.create(structure=structure, name='Basic', component_type=SalaryComponent.TYPE_EARNING,
                                       calculation_type=SalaryComponent.CALC_PCT_CTC, value=Decimal('100'), order=0)
        EmployeeSalaryConfig.objects.create(employee=self.employee, salary_structure=structure, annual_ctc=Decimal('360000'),
                                            effective_from=datetime.date(2025, 1, 1))
        self.cycle.refresh_from_db()
        process_payroll_cycle(self.cycle)
        return EmployeePayslip.objects.get(cycle=self.cycle, employee=self.employee)

    def test_new_run_waits_for_hr_with_no_manager_rows(self):
        self.assertEqual(self.cycle.status, PayrollCycle.STATUS_ATTENDANCE_PENDING)
        self._as(self.hr).get(reverse('payroll-manager-approvals', kwargs={'pk': self.cycle.pk}))
        self.assertFalse(ManagerAttendanceApproval.objects.filter(cycle=self.cycle).exists())   # not auto-seeded either
        cycle = self._summary().data['data']['cycle']
        self.assertEqual((cycle['approval_levels'], cycle['can_edit_days'], cycle['is_submitted']), ('HR', True, False))

    def test_summary_carries_the_payslip_figures(self):
        row = self._row()
        self.assertEqual((row['absent_days'], row['half_days'], row['late_days']), (2, 1, 3))
        self.assertEqual((row['late_lop'], row['leave_lop'], row['lop_days']), (1.0, 1.0, 4.5))
        self.assertEqual((row['pay_days'], row['paid_days']), (30, 25.5))
        self.assertEqual(self._submit().status_code, 200)
        payslip = self._process()
        self.assertEqual(payslip.lop_days, Decimal('4.5'))
        self.assertEqual(payslip.total_working_days, 30)

    def test_absent_to_present_cuts_one_lop_day_and_the_payslip_follows(self):
        self.assertEqual(self._edit(3, 'present').status_code, 200)
        self.assertEqual(self._row()['lop_days'], 3.5)
        self.assertEqual(self._submit().status_code, 200)
        self.assertEqual(self._process().lop_days, Decimal('3.5'))

    def test_daily_list_has_what_the_day_editor_needs(self):
        self._edit(3, 'present', reason='Was on site')
        url = reverse('payroll-employee-daily', kwargs={'pk': self.cycle.pk, 'employee_pk': str(self.employee.pk)})
        data = self._as(self.hr).get(url).data['data']
        by_date = {d['date']: d for d in data['days']}
        self.assertEqual(len(by_date), 30)
        self.assertTrue(by_date['2025-11-03']['record_id'] and by_date['2025-11-03']['hr_changed'])
        self.assertIsNone(by_date['2025-11-12']['record_id'])
        self.assertTrue(by_date['2025-11-12']['leave']['is_unpaid'])
        self.assertTrue(data['state']['can_edit_days'])
        record = AttendanceRecord.objects.get(employee=self.employee, date=_day(3))
        self.assertTrue(AttendanceAuditLog.objects.filter(record=record, remarks='Was on site').exists())

    def test_a_reason_is_required(self):
        self.assertEqual(self._edit(3, 'present', reason='').status_code, 400)
        self.assertEqual(AttendanceRecord.objects.get(employee=self.employee, date=_day(3)).status, 'absent')

    def test_a_day_with_no_record_is_created_and_counted(self):
        response = self._as(self.hr).post('/api/attendance/records/create/', {
            'employee_id': str(self.employee.pk), 'date': str(_day(13)), 'status': 'absent', 'reason': 'No show'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(self._row()['lop_days'], 5.5)

    def test_users_without_the_payroll_right_are_refused(self):
        for user in (self.branch_hr_no_payroll, self.employee):
            self.assertEqual(self._summary(user).status_code, 403)
            self.assertEqual(self._submit(user).status_code, 403)
        self.cycle.refresh_from_db()
        self.assertEqual(self.cycle.status, PayrollCycle.STATUS_ATTENDANCE_PENDING)

    def test_another_branch_is_refused(self):
        self.assertEqual(self._summary(self.other_hr).status_code, 403)
        self.assertEqual(self._submit(self.other_hr).status_code, 403)

    def test_hr_submits_and_the_days_lock(self):
        response = self._submit()
        self.assertEqual(response.status_code, 200, response.data)
        self.cycle.refresh_from_db()
        self.assertEqual(self.cycle.status, PayrollCycle.STATUS_ATTENDANCE_APPROVED)
        self.assertEqual(self.cycle.attendance_approved_by_l2, self.hr)
        self.assertIsNotNone(self.cycle.hr_self_approved_at)
        self.assertTrue(AuditLog.objects.filter(action='payroll_attendance_submitted_by_hr', object_id=str(self.cycle.id)).exists())
        self.assertEqual(self._edit(3, 'present').status_code, 409)
        self.assertEqual(self._submit().status_code, 400)   # no longer pending
        cycle = self._summary().data['data']['cycle']
        self.assertEqual((cycle['is_submitted'], cycle['can_edit_days'], cycle['submitted_by']), (True, False, 'Review HR'))

    def test_admin_can_change_a_day_and_submit(self):
        self.assertEqual(self._edit(3, 'present', user=self.admin).status_code, 200)
        self.assertEqual(self._row(self.admin)['lop_days'], 3.5)
        self.assertEqual(self._submit(self.admin).status_code, 200)
        self.cycle.refresh_from_db()
        self.assertEqual(self.cycle.attendance_approved_by_l2, self.admin)

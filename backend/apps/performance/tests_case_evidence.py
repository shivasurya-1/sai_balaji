"""Work evidence on a Review Case: who may read it, pay for Admin only, and the attendance and site summaries."""
from datetime import date, timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_user
from apps.attendance.models import AttendanceRecord
from apps.performance.services_case_evidence import work_evidence
from apps.performance.tests_cases import CaseFixture


class EvidenceTests(CaseFixture):
    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        self.case.period_start, self.case.period_end = today - timedelta(days=30), today
        self.case.save(update_fields=['period_start', 'period_end'])
        for offset, status, is_late in [(1, 'present', False), (2, 'present', True), (3, 'absent', False), (4, 'half_day', False)]:
            AttendanceRecord.objects.create(employee=self.employee, date=today - timedelta(days=offset), status=status, is_late=is_late)

    def get(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client.get(reverse('review-case-evidence', args=[self.case.pk]))

    def test_attendance_is_summarised_for_the_period(self):
        attendance = work_evidence(self.case, include_pay=False)['attendance']
        self.assertEqual(attendance['working_days'], 4)
        self.assertEqual(attendance['present_days'], 2.5)  # two present + one half day
        self.assertEqual(attendance['absent_days'], 1)
        self.assertEqual(attendance['late_marks'], 1)
        self.assertEqual(attendance['attendance_percent'], 62.5)

    def test_admin_sees_the_evidence_with_pay(self):
        response = self.get(self.admin)
        self.assertEqual(response.status_code, 200)
        self.assertIn('current_annual_ctc', response.data['data'])

    def test_a_person_asked_sees_the_evidence_but_never_the_pay(self):
        self.ask(self.manager)
        response = self.get(self.manager)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('current_annual_ctc', response.data['data'])
        self.assertEqual(response.data['data']['attendance']['working_days'], 4)

    def test_someone_not_asked_gets_nothing(self):
        outsider = make_user('stranger@example.com', full_name='Stranger')
        self.assertEqual(self.get(outsider).status_code, 404)

    def test_the_period_never_starts_before_joining(self):
        self.employee.date_of_joining = timezone.localdate() - timedelta(days=10)
        self.employee.save(update_fields=['date_of_joining'])
        self.case.period_start = None
        self.case.save(update_fields=['period_start'])
        self.case.refresh_from_db()
        period = work_evidence(self.case, include_pay=False)['period']
        self.assertEqual(date.fromisoformat(period['start']), self.employee.date_of_joining)

"""Project shifts: workers of a site go on shifts; managers see who is on each shift on a day and who is free."""
from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_user
from apps.accounts.models import AuditLog
from apps.attendance.models import AttendanceRecord
from apps.branch.models import Branch, City, State
from apps.hrms.models import LeaveRequest
from apps.hrms.models_project import Project
from apps.hrms.models_project_shift import ProjectShift, ProjectShiftAssignment
from apps.hrms.services_project_shifts import ShiftAssignmentError, assign_to_shift, shift_availability
from apps.hrms.services_project_sites import assign_to_project

_count = [0]


def _person():
    _count[0] += 1
    return make_user(f'shift{_count[0]}@example.com', employee_id=f'PS{_count[0]:04d}', full_name=f'Worker {_count[0]}')


class ProjectShiftTests(TestCase):
    def setUp(self):
        state = State.objects.create(name='Shift State', code='SS')
        branch = Branch.objects.create(branch_code='SHFT', branch_name='Shift Branch', address='x', state=state,
                                       city=City.objects.create(name='Shift City', state=state))
        self.manager = _person()
        self.project = Project.objects.create(code='SITE-S1', name='Shift Site', branch=branch, start_date=date(2026, 1, 1))
        self.other = Project.objects.create(code='SITE-S2', name='Other Site', branch=branch, start_date=date(2026, 1, 1))
        self.morning = ProjectShift.objects.create(project=self.project, name='Morning', start_time='06:00', end_time='14:00', workers_needed=2)
        self.workers = [_person() for _ in range(3)]
        assign_to_project(self.workers, self.project, date(2026, 11, 1), self.manager)
        self.day = date(2026, 12, 2)

    def test_availability_shows_shift_members_their_status_and_who_is_free(self):
        assign_to_shift(self.workers[:2], self.morning, date(2026, 12, 1), self.manager)
        LeaveRequest.objects.create(employee=self.workers[0], leave_type='casual', start_date=self.day, end_date=self.day,
                                    total_days=1, reason='x', status='approved')
        AttendanceRecord.objects.create(employee=self.workers[1], date=self.day, status='present')
        result = shift_availability(self.project, self.day)
        morning = result['shifts'][0]
        statuses = {member['id']: member['status'] for member in morning['workers']}
        self.assertEqual(statuses[str(self.workers[0].pk)], 'on_leave')
        self.assertEqual(statuses[str(self.workers[1].pk)], 'present')
        self.assertEqual((morning['available'], morning['short_by']), (1, 1))
        self.assertEqual([member['id'] for member in result['not_on_a_shift']], [str(self.workers[2].pk)])

    def test_moving_shift_closes_the_previous_one_and_other_sites_are_refused(self):
        evening = ProjectShift.objects.create(project=self.project, name='Evening', start_time='14:00', end_time='22:00')
        assign_to_shift([self.workers[0]], self.morning, date(2026, 12, 1), self.manager)
        assign_to_shift([self.workers[0]], evening, date(2026, 12, 10), self.manager)
        first = ProjectShiftAssignment.objects.get(employee=self.workers[0], shift=self.morning)
        self.assertEqual(first.effective_to, date(2026, 12, 9))
        elsewhere = ProjectShift.objects.create(project=self.other, name='Night', start_time='22:00', end_time='06:00')
        with self.assertRaises(ShiftAssignmentError):
            assign_to_shift([self.workers[1]], elsewhere, date(2026, 12, 10), self.manager)

    def test_choosing_another_shift_for_the_same_day_corrects_it(self):
        evening = ProjectShift.objects.create(project=self.project, name='Evening', start_time='14:00', end_time='22:00')
        assign_to_shift([self.workers[0]], self.morning, self.day, self.manager)
        self.assertEqual(assign_to_shift([self.workers[0]], evening, self.day, self.manager), 1)
        row = ProjectShiftAssignment.objects.get(employee=self.workers[0])
        self.assertEqual((row.shift, row.effective_from, row.effective_to), (evening, self.day, None))
        log = AuditLog.objects.filter(action='shift_assigned', object_id=str(self.workers[0].pk)).latest('created_at')
        self.assertEqual((log.changes['previous_shift'], log.changes['shift']), ('Morning', 'Evening'))

    def test_a_day_before_the_current_shift_is_refused_and_says_why(self):
        evening = ProjectShift.objects.create(project=self.project, name='Evening', start_time='14:00', end_time='22:00')
        assign_to_shift([self.workers[0]], self.morning, self.day, self.manager)
        with self.assertRaisesMessage(ShiftAssignmentError, 'is on the Morning shift from 02 Dec 2026'):
            assign_to_shift([self.workers[0]], evening, date(2026, 12, 1), self.manager)

    def test_assigning_through_the_api_puts_the_worker_on_the_shift(self):
        client = APIClient()
        client.force_authenticate(make_user('shift_admin@example.com', employee_id='PSADMIN', is_superuser=True))
        response = client.post(f'/api/projects/shifts/{self.morning.pk}/assign/',
                               {'employee_ids': [str(self.workers[0].pk)], 'effective_from': '2026-12-02'}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        data = client.get(f'/api/projects/{self.project.pk}/shift-availability/?date=2026-12-02').json()['data']
        self.assertEqual([member['id'] for member in data['shifts'][0]['workers']], [str(self.workers[0].pk)])


class ProjectManagerApproverTests(TestCase):
    """Approval rules can send L1 to the Project Manager of the employee's site (requirements: leave goes PM -> HR)."""

    def test_site_manager_approves_and_reporting_manager_is_the_fallback(self):
        from apps.accounts.services_approval import resolve_approver

        state = State.objects.create(name='Approver State', code='ZQ')
        branch = Branch.objects.create(branch_code='APRV', branch_name='Approver Branch', address='x', state=state,
                                       city=City.objects.create(name='Approver City', state=state))
        site_manager, boss = _person(), _person()
        worker = _person()
        worker.reporting_manager = boss
        worker.save(update_fields=['reporting_manager'])
        self.assertEqual(resolve_approver('project_manager', worker), boss)       # no site yet: reporting manager
        site = Project.objects.create(code='SITE-PM', name='PM Site', branch=branch, start_date=date(2026, 1, 1),
                                      project_manager=site_manager)
        assign_to_project([worker], site, date(2026, 11, 1), boss)
        self.assertEqual(resolve_approver('project_manager', worker), site_manager)

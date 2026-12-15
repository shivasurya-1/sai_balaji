"""Company employee ID format: E/W + joining month/year + monthly sequence, E- + running number for temporary workers."""
from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, HireAction
from apps.accounts.models_employee_id import EmployeeIdScheme
from apps.accounts.services_employee_id import (
    format_error, is_temporary, issue_employee_id, release_employee_id, renumber_after_type_change,
)

NOV_24 = date(2024, 11, 18)


class IssueEmployeeIdTests(TestCase):
    def test_first_employee_of_the_month(self):
        self.assertEqual(issue_employee_id('Permanent', NOV_24), 'E1124001')

    def test_continues_after_ids_loaded_from_the_client(self):
        make_user('a@example.com', employee_id='E1124002', employee_type='Permanent')
        self.assertEqual(issue_employee_id('Permanent', NOV_24), 'E1124003')

    def test_each_issue_takes_the_next_number_before_anyone_is_saved(self):
        self.assertEqual(issue_employee_id('Permanent', NOV_24), 'E1124001')
        self.assertEqual(issue_employee_id('Permanent', NOV_24), 'E1124002')

    def test_workers_and_employees_count_separately(self):
        make_user('a@example.com', employee_id='E1124005', employee_type='Permanent')
        self.assertEqual(issue_employee_id('Worker', NOV_24), 'W1124001')

    def test_each_month_starts_again(self):
        make_user('a@example.com', employee_id='E1124009', employee_type='Permanent')
        self.assertEqual(issue_employee_id('Permanent', date(2024, 12, 2)), 'E1224001')

    def test_temporary_numbers_run_on_and_ignore_the_month(self):
        make_user('a@example.com', employee_id='E-007', employee_type='Temporary')
        self.assertEqual(issue_employee_id('Temporary', NOV_24), 'E-008')
        self.assertEqual(issue_employee_id('Temporary', date(2026, 1, 5)), 'E-009')

    def test_draft_reservation_counts_and_can_be_released(self):
        reserved = issue_employee_id('Permanent', NOV_24)
        self.assertTrue(release_employee_id(reserved))
        self.assertEqual(issue_employee_id('Permanent', NOV_24), reserved)

    def test_release_refuses_an_id_that_is_not_the_newest(self):
        first = issue_employee_id('Permanent', NOV_24)
        issue_employee_id('Permanent', NOV_24)
        self.assertFalse(release_employee_id(first))

    def test_letters_follow_the_settings(self):
        scheme = EmployeeIdScheme.current()
        scheme.employee_letter, scheme.sequence_digits = 'SB', 4
        scheme.save()
        self.assertEqual(issue_employee_id('Permanent', NOV_24), 'SB11240001')

    def test_unfinished_hire_draft_number_is_not_reissued(self):
        draft_number = 'E1124004'
        HireAction.objects.create(reason=HireAction.REASON_NEW_POSITION, effective_from=NOV_24, status=HireAction.STATUS_DRAFT,
                                  reserved_employee_id=draft_number, position=self._position())
        self.assertEqual(issue_employee_id('Permanent', NOV_24), 'E1124005')

    @staticmethod
    def _position():
        from apps.accounts.models import OrgUnit, Position
        unit = OrgUnit.objects.create(name='ID test unit')
        return Position.objects.create(org_unit=unit, title='ID test seat', grade='L1')


class FormatTests(TestCase):
    def test_valid_ids(self):
        self.assertIsNone(format_error('E1124002', 'Permanent'))
        self.assertIsNone(format_error('W0326001', 'Worker'))
        self.assertIsNone(format_error('E-001', 'Temporary'))

    def test_invalid_ids(self):
        self.assertIsNotNone(format_error('E1324002', 'Permanent'))  # month 13
        self.assertIsNotNone(format_error('W1124002', 'Permanent'))  # worker letter on an employee
        self.assertIsNotNone(format_error('E1124002', 'Temporary'))
        self.assertIsNotNone(format_error('10000001', 'Permanent'))


class TemporaryWorkerTests(TestCase):
    def test_becoming_an_employee_renumbers_from_the_original_joining_date(self):
        make_user('a@example.com', employee_id='E1124001', employee_type='Permanent')
        temp = make_user('t@example.com', employee_id='E-004', employee_type='Temporary', date_of_joining=NOV_24)
        self.assertTrue(is_temporary(temp))
        temp.employee_type = 'Permanent'
        temp.save(update_fields=['employee_type'])
        self.assertEqual(renumber_after_type_change(temp, 'Temporary'), 'E1124002')
        temp.refresh_from_db()
        self.assertEqual(temp.employee_id, 'E1124002')
        self.assertTrue(AuditLog.objects.filter(action='employee_id_renumbered', changes__from='E-004').exists())

    def test_other_type_changes_keep_the_id(self):
        person = make_user('p@example.com', employee_id='E1124001', employee_type='Contract', date_of_joining=NOV_24)
        person.employee_type = 'Permanent'
        self.assertIsNone(renumber_after_type_change(person, 'Contract'))

    def test_records_follow_the_person_and_the_old_id_is_never_reissued(self):
        from apps.attendance.services_device_push import resolve_device_employee
        from apps.hrms.models_project_assignment import ProjectAssignment

        temp = make_user('t@example.com', employee_id='E-004', employee_type='Temporary', date_of_joining=NOV_24)
        ProjectAssignment.objects.create(assignment_id=1, employee_code='E-004', project_id=1, project_name='Site')
        temp.employee_type = 'Worker'
        temp.save(update_fields=['employee_type'])
        renumber_after_type_change(temp, 'Temporary')
        self.assertTrue(ProjectAssignment.objects.filter(employee_code='W1124001').exists())
        self.assertEqual(resolve_device_employee(None, 'E-004'), temp)
        self.assertEqual(issue_employee_id('Temporary', NOV_24), 'E-005')

    def test_hr_changing_type_and_joining_date_together_renumbers_from_the_new_date(self):
        admin = make_user('admin2@example.com', make_role('id_admin2', permission_codenames=['settings.edit', 'employees.edit', 'employees.view']))
        temp = make_user('t@example.com', employee_id='E-004', employee_type='Temporary', date_of_joining=date(2024, 10, 1))
        client = APIClient()
        client.force_authenticate(admin)
        response = client.patch('/api/employees/E-004/', {'employee_type': 'Permanent', 'date_of_joining': '2024-11-18'}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        temp.refresh_from_db()
        self.assertEqual((temp.employee_id, temp.legacy_employee_code), ('E1124001', 'E-004'))

    def test_payroll_never_applies_pf_or_esi(self):
        from apps.payroll.engine.legacy import _esi_mode, _pf_applies
        from apps.payroll.models import EmployeeSalaryConfig

        temp = make_user('t@example.com', employee_id='E-001', employee_type='Temporary')
        config = EmployeeSalaryConfig(employee=temp, pf_mode=EmployeeSalaryConfig.PF_MODE_CAPPED)
        self.assertFalse(_pf_applies(config, None))
        self.assertEqual(_esi_mode(config), EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE)


class EmployeeIdFormatApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = make_user('admin@example.com', make_role('id_admin', permission_codenames=['settings.edit']))
        self.employee = make_user('emp@example.com', make_role('id_employee'))

    def test_admin_reads_and_saves_the_format(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get('/api/settings/employee-id-format/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['data']['employee_letter'], 'E')
        response = self.client.put('/api/settings/employee-id-format/', {'worker_letter': 'w'}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(EmployeeIdScheme.current().worker_letter, 'W')

    def test_letters_must_differ(self):
        self.client.force_authenticate(self.admin)
        response = self.client.put('/api/settings/employee-id-format/', {'worker_letter': 'E'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_employee_cannot_change_it(self):
        self.client.force_authenticate(self.employee)
        response = self.client.put('/api/settings/employee-id-format/', {'worker_letter': 'X'}, format='json')
        self.assertEqual(response.status_code, 403)

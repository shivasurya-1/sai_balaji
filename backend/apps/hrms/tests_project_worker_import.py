"""Assigning workers to a project from Excel: the sample, the check, the save, and who may use it."""
from __future__ import annotations

import io
from datetime import date

import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog
from apps.accounts.tests_employee_scope import make_branch
from apps.hrms.models_project import Project, ProjectSiteAssignment
from apps.hrms.services_project_site_import import HEADERS, SHEET_NAME, WORKER_LIST_SHEET
from apps.hrms.services_project_sites import assign_to_project


def _upload(workbook) -> SimpleUploadedFile:
    buffer = io.BytesIO()
    workbook.save(buffer)
    return SimpleUploadedFile('filled.xlsx', buffer.getvalue())


def _sheet(rows, headers=HEADERS) -> SimpleUploadedFile:
    workbook = openpyxl.Workbook()
    workbook.active.title = SHEET_NAME
    for row in [headers, *rows]:
        workbook.active.append(row)
    return _upload(workbook)


class ProjectWorkerImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hyd = make_branch('PWI-HYD', 'Import Hyderabad')
        cls.vzg = make_branch('PWI-VZG', 'Import Vizag')
        role = make_role('pwi_branch_admin', permission_codenames=['projects.manage'])
        cls.admin = make_user('pwi_super@example.com', employee_id='PWI000', is_superuser=True)
        cls.branch_admin = make_user('pwi_ba@example.com', role=role, employee_id='PWI100', branch='Import Hyderabad')
        cls.plain = make_user('pwi_plain@example.com', employee_id='PWI101', branch='Import Hyderabad')
        cls.ravi = make_user('pwi_ravi@example.com', employee_id='W-901', full_name='Ravi Teja', branch='Import Hyderabad')
        cls.asha = make_user('pwi_asha@example.com', employee_id='90210', full_name='Asha Rani', branch='Import Hyderabad')
        cls.far = make_user('pwi_far@example.com', employee_id='W-903', full_name='Far Away', branch='Import Vizag')
        start = date(2026, 1, 1)
        cls.site = Project.objects.create(code='PWI-A', name='Site A', branch=cls.hyd, start_date=start)
        cls.other = Project.objects.create(code='PWI-B', name='Site B', branch=cls.hyd, start_date=start)
        cls.url = f'/api/projects/{cls.site.id}/workers/import/'

    def _client(self, user) -> APIClient:
        client = APIClient()
        client.force_authenticate(user)
        return client

    def _post(self, upload, user=None, dry_run=False):
        url = self.url + ('?dry_run=1' if dry_run else '')
        return self._client(user or self.admin).post(url, {'file': upload}, format='multipart')

    def _rows_at_site(self):
        return ProjectSiteAssignment.objects.filter(project=self.site)

    def test_check_explains_each_row_and_saves_nothing(self):
        assign_to_project([self.ravi], self.other, date(2026, 2, 1), self.admin)
        assign_to_project([self.plain], self.site, date(2026, 2, 1), self.admin)
        rows = [['w-901', 'Ravi', date(2026, 3, 10), ''], [90210, '', '10-03-2026', ''], ['PWI101', '', '', '']]
        response = self._post(_sheet(rows), dry_run=True)
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()['data']
        self.assertEqual([row['action'] for row in data['rows']], ['move', 'new', 'already_here'])
        self.assertEqual(data['rows'][0]['moves_from'], 'Site B')
        self.assertEqual((data['to_assign'], data['already_here'], data['errors']), (2, 1, []))
        self.assertEqual(self._rows_at_site().count(), 1)

    def test_import_moves_workers_closes_the_old_site_and_is_audited(self):
        assign_to_project([self.ravi], self.other, date(2026, 2, 1), self.admin)
        response = self._post(_sheet([['W-901', '', date(2026, 3, 10), 'More masons'], ['90210', '', date(2026, 3, 12), '']]))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['data']['assigned'], 2)
        old = ProjectSiteAssignment.objects.get(project=self.other, employee=self.ravi)
        self.assertEqual(old.effective_to, date(2026, 3, 9))
        new = self._rows_at_site().get(employee=self.ravi)
        self.assertEqual((new.effective_from, new.reason, new.assigned_by), (date(2026, 3, 10), 'More masons', self.admin))
        self.assertEqual(self._rows_at_site().get(employee=self.asha).effective_from, date(2026, 3, 12))
        log = AuditLog.objects.get(action='project_site_import', object_id=str(self.site.id))
        self.assertEqual([worker['employee'] for worker in log.changes['workers']], ['W-901', '90210'])

    def test_empty_start_date_means_today(self):
        self.assertEqual(self._post(_sheet([['W-901', '', '', '']])).status_code, 200)
        self.assertEqual(self._rows_at_site().get().effective_from, date.today())

    def test_one_bad_row_stops_the_whole_sheet_and_every_problem_is_listed(self):
        assign_to_project([self.plain], self.other, date(2026, 5, 1), self.admin)
        rows = [
            ['W-901', '', date(2026, 3, 10), ''], ['W-901', '', '', ''], ['NOBODY', '', '', ''], ['', 'No Id', '', ''],
            ['90210', 'Somebody Else', '', ''], ['W-903', '', 'soon', ''], ['PWI101', '', date(2026, 4, 1), ''],
            ['PWI100', '', date(2025, 1, 1), ''],
        ]
        response = self._post(_sheet(rows))
        self.assertEqual(response.status_code, 400)
        errors = response.json()['data']['errors']
        self.assertEqual([item['row'] for item in errors], [3, 4, 5, 6, 7, 8, 9])
        expected = ['already on row 2', 'No active employee', 'missing', 'belongs to Asha Rani', 'is not a date',
                    'must start after it', 'cannot start earlier']
        for item, words in zip(errors, expected, strict=True):
            self.assertIn(words, item['error'])
        self.assertEqual(self._rows_at_site().count(), 0)

    def test_sample_can_be_filled_and_uploaded_even_when_saved_on_another_sheet(self):
        response = self._client(self.admin).get(self.url + 'sample/')
        self.assertEqual(response.status_code, 200)
        workbook = openpyxl.load_workbook(io.BytesIO(response.content))
        self.assertEqual(workbook.sheetnames, [SHEET_NAME, WORKER_LIST_SHEET, 'Instructions'])
        workbook[SHEET_NAME]['A4'] = 'W-901'
        workbook.active = workbook.sheetnames.index(WORKER_LIST_SHEET)
        data = self._post(_upload(workbook), dry_run=True).json()['data']
        self.assertEqual([row['employee_code'] for row in data['rows']], ['W-901'])
        self.assertEqual(data['errors'], [])

    def test_untouched_sample_and_wrong_files_are_refused(self):
        sample = self._client(self.admin).get(self.url + 'sample/').content
        self.assertIn('no workers', self._post(SimpleUploadedFile('s.xlsx', sample)).json()['message'])
        worker_list = _sheet([['W-901', 'Ravi Teja', 'Worker', '']], headers=['Employee ID', 'Employee Name', 'Type', 'Works At Today'])
        self.assertIn('columns are missing', self._post(worker_list).json()['message'])
        self.assertEqual(self._post(SimpleUploadedFile('s.xlsx', b'not excel')).status_code, 400)
        self.assertEqual(self._post(SimpleUploadedFile('s.pdf', b'x')).status_code, 400)
        self.assertEqual(self._rows_at_site().count(), 0)

    def test_branch_admin_only_reaches_their_own_branch(self):
        response = self._post(_sheet([['W-903', '', '', '']]), user=self.branch_admin, dry_run=True)
        self.assertIn('No active employee', response.json()['data']['errors'][0]['error'])
        self.assertNotIn('Far Away', response.content.decode())
        content = self._client(self.branch_admin).get(self.url + 'sample/').content
        listed = openpyxl.load_workbook(io.BytesIO(content))[WORKER_LIST_SHEET].iter_rows(min_row=2, values_only=True)
        codes = [row[0] for row in listed]
        self.assertIn('W-901', codes)
        self.assertNotIn('W-903', codes)
        far_site = Project.objects.create(code='PWI-C', name='Site C', branch=self.vzg, start_date=date(2026, 1, 1))
        client = self._client(self.branch_admin)
        self.assertEqual(client.get(f'/api/projects/{far_site.id}/workers/import/sample/').status_code, 404)

    def test_needs_the_manage_permission(self):
        self.assertEqual(self._post(_sheet([['W-901', '', '', '']]), user=self.plain).status_code, 403)
        self.assertEqual(self._client(self.plain).get(self.url + 'sample/').status_code, 403)

    def test_completed_project_is_refused(self):
        Project.objects.filter(pk=self.site.pk).update(status=Project.STATUS_COMPLETED)
        self.assertIn('completed', self._post(_sheet([['W-901', '', '', '']])).json()['message'])

    def test_a_longer_sheet_runs_no_more_queries(self):
        people = [make_user(f'pwi_many{n}@example.com', employee_id=f'MANY{n}', branch='Import Hyderabad') for n in range(12)]
        assign_to_project(people, self.other, date(2026, 2, 1), self.admin)
        few, many = self._queries_for(people[:2]), self._queries_for(people[2:])
        self.assertEqual(few, many)

    def _queries_for(self, people) -> int:
        with CaptureQueriesContext(connection) as captured:
            self.assertEqual(self._post(_sheet([[person.employee_id, '', '', ''] for person in people])).status_code, 200)
        return len(captured)

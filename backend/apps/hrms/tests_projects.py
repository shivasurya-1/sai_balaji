"""Projects (sites), assigning and moving workers with history, headcount, scoping, and regions."""
from __future__ import annotations

from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.tests_employee_scope import make_branch
from apps.branch.models import Region
from apps.hrms.models_project import Project, ProjectSiteAssignment
from apps.hrms.services_project_sites import (
    SiteAssignmentError,
    assign_to_project,
    current_project,
    end_assignment,
    headcounts,
)


def _project(code, branch, **extra) -> Project:
    extra.setdefault('start_date', date(2026, 1, 1))
    return Project.objects.create(code=code, name=f'Project {code}', branch=branch, **extra)


class SiteAssignmentServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.branch = make_branch('PRJ-HYD', 'Projects Hyderabad')
        cls.admin = make_user('prj_admin@test.com', employee_id='PRJ000', is_superuser=True)
        cls.worker = make_user('prj_w1@test.com', employee_id='PRJ001', branch='Projects Hyderabad')
        cls.site_a = _project('SITE-A', cls.branch)
        cls.site_b = _project('SITE-B', cls.branch)

    def test_transfer_closes_previous_site_and_keeps_history(self):
        assign_to_project([self.worker], self.site_a, date(2026, 2, 1), self.admin)
        assign_to_project([self.worker], self.site_b, date(2026, 3, 15), self.admin, reason='site moved')

        history = list(ProjectSiteAssignment.objects.filter(employee=self.worker).order_by('effective_from'))
        self.assertEqual([row.project_id for row in history], [self.site_a.id, self.site_b.id])
        self.assertEqual(history[0].effective_to, date(2026, 3, 14))
        self.assertIsNone(history[1].effective_to)
        self.assertEqual(current_project(self.worker, date(2026, 3, 1)), self.site_a)
        self.assertEqual(current_project(self.worker, date(2026, 3, 15)), self.site_b)

    def test_assigning_to_the_same_site_again_changes_nothing(self):
        assign_to_project([self.worker], self.site_a, date(2026, 2, 1), self.admin)
        self.assertEqual(assign_to_project([self.worker], self.site_a, date(2026, 4, 1), self.admin), [])
        self.assertEqual(ProjectSiteAssignment.objects.filter(employee=self.worker).count(), 1)

    def test_cannot_start_before_the_current_assignment(self):
        assign_to_project([self.worker], self.site_a, date(2026, 2, 1), self.admin)
        with self.assertRaises(SiteAssignmentError):
            assign_to_project([self.worker], self.site_b, date(2026, 2, 1), self.admin)

    def test_cannot_start_before_the_project(self):
        with self.assertRaises(SiteAssignmentError):
            assign_to_project([self.worker], self.site_a, date(2025, 12, 31), self.admin)

    def test_completed_project_takes_no_workers(self):
        done = _project('SITE-DONE', self.branch, status=Project.STATUS_COMPLETED)
        with self.assertRaises(SiteAssignmentError):
            assign_to_project([self.worker], done, date(2026, 2, 1), self.admin)

    def test_database_allows_only_one_open_site_per_worker(self):
        ProjectSiteAssignment.objects.create(project=self.site_a, employee=self.worker, effective_from=date(2026, 2, 1))
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProjectSiteAssignment.objects.create(project=self.site_b, employee=self.worker, effective_from=date(2026, 3, 1))

    def test_end_assignment_and_headcount(self):
        other = make_user('prj_w2@test.com', employee_id='PRJ002', branch='Projects Hyderabad')
        assign_to_project([self.worker, other], self.site_a, date(2026, 2, 1), self.admin)
        self.assertEqual(headcounts([self.site_a.id], date(2026, 2, 10)), {self.site_a.id: 2})
        end_assignment(other, date(2026, 2, 28), self.admin)
        self.assertEqual(headcounts([self.site_a.id], date(2026, 3, 1)), {self.site_a.id: 1})


class ProjectApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hyd = make_branch('PRJ-API-HYD', 'Api Hyderabad')
        cls.vzg = make_branch('PRJ-API-VZG', 'Api Vizag')
        manager_role = make_role('prj_branch_admin', permission_codenames=['projects.manage'])
        cls.branch_admin = make_user('prj_ba@test.com', role=manager_role, employee_id='PRJ100', branch='Api Hyderabad')
        cls.plain = make_user('prj_plain@test.com', employee_id='PRJ101', branch='Api Hyderabad')
        cls.local_worker = make_user('prj_lw@test.com', employee_id='PRJ102', branch='Api Hyderabad')
        cls.far_worker = make_user('prj_fw@test.com', employee_id='PRJ103', branch='Api Vizag')
        cls.hyd_site = _project('API-HYD', cls.hyd)
        cls.vzg_site = _project('API-VZG', cls.vzg)

    def _client(self, user) -> APIClient:
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_employee_without_permission_cannot_list(self):
        self.assertEqual(self._client(self.plain).get('/api/projects/').status_code, 403)

    def test_branch_admin_sees_only_own_branch_projects(self):
        response = self._client(self.branch_admin).get('/api/projects/')
        self.assertEqual(response.status_code, 200)
        codes = {row['code'] for row in response.json()['data']['results']}
        self.assertEqual(codes, {'API-HYD'})
        self.assertEqual(self._client(self.branch_admin).get(f'/api/projects/{self.vzg_site.id}/').status_code, 404)

    def test_branch_admin_adds_project_only_in_own_branch(self):
        client = self._client(self.branch_admin)
        body = {'code': 'NEW-1', 'name': 'New site', 'branch': self.hyd.id, 'start_date': '2026-06-01'}
        self.assertEqual(client.post('/api/projects/', body, format='json').status_code, 201)
        body = {'code': 'NEW-2', 'name': 'Far site', 'branch': self.vzg.id, 'start_date': '2026-06-01'}
        self.assertEqual(client.post('/api/projects/', body, format='json').status_code, 403)

    def test_geofence_needs_coordinates(self):
        body = {'code': 'GEO-1', 'name': 'Geo', 'branch': self.hyd.id, 'start_date': '2026-06-01', 'geofencing_enabled': True}
        self.assertEqual(self._client(self.branch_admin).post('/api/projects/', body, format='json').status_code, 400)

    def test_bulk_assign_and_list_workers(self):
        client = self._client(self.branch_admin)
        response = client.post(
            f'/api/projects/{self.hyd_site.id}/workers/',
            {'employees': [str(self.local_worker.id), str(self.plain.id)], 'effective_from': '2026-02-01'}, format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        listing = client.get(f'/api/projects/{self.hyd_site.id}/workers/?on=2026-02-02').json()['data']
        self.assertEqual(listing['count'], 2)

    def test_branch_admin_cannot_assign_worker_from_another_branch(self):
        response = self._client(self.branch_admin).post(
            f'/api/projects/{self.hyd_site.id}/workers/',
            {'employees': [str(self.far_worker.id)], 'effective_from': '2026-02-01'}, format='json',
        )
        self.assertEqual(response.status_code, 403)


class RegionApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.superuser = make_user('reg_super@test.com', employee_id='REG000', is_superuser=True)
        cls.viewer = make_user('reg_view@test.com', employee_id='REG001', role=make_role('reg_view', permission_codenames=['branches.view']))

    def _client(self, user) -> APIClient:
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_create_and_link_a_branch(self):
        response = self._client(self.superuser).post('/api/branch/regions/', {'code': 'south', 'name': 'South'}, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        region = Region.objects.get(code='SOUTH')
        branch = make_branch('REG-HYD', 'Region Hyderabad')
        branch.region = region
        branch.save(update_fields=['region'])
        listing = self._client(self.viewer).get('/api/branch/regions/').json()['data']['results']
        self.assertEqual([(row['code'], row['branch_count']) for row in listing], [('SOUTH', 1)])

    def test_viewer_cannot_create(self):
        self.assertEqual(self._client(self.viewer).post('/api/branch/regions/', {'code': 'N', 'name': 'North'}, format='json').status_code, 403)

    def test_region_with_branches_cannot_be_deactivated(self):
        region = Region.objects.create(code='EAST', name='East')
        branch = make_branch('REG-VZG', 'Region Vizag')
        branch.region = region
        branch.save(update_fields=['region'])
        response = self._client(self.superuser).patch(f'/api/branch/regions/{region.id}/', {'is_active': False}, format='json')
        self.assertEqual(response.status_code, 400)

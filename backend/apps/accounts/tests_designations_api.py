"""Stage 4 tests: Designation master CRUD API and Holiday state filter."""
from datetime import date

from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog
from apps.accounts.models_org_masters import Designation
from apps.accounts.views.designations import DesignationDetailView, DesignationListCreateView
from apps.branch.models import State
from apps.hrms.models import Holiday
from apps.hrms.views.holidays import HolidayListCreateView


class Stage4DesignationsAndHolidayFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_role = make_role('s4_admin', permission_codenames=['org_chart.view', 'org_structure.create', 'org_structure.edit', 'org_structure.delete'])
        cls.viewer_role = make_role('s4_viewer', permission_codenames=['org_chart.view'])
        cls.admin = make_user('s4.admin@example.com', employee_id='S4001', role=cls.admin_role, is_superuser=True)
        cls.viewer = make_user('s4.viewer@example.com', employee_id='S4002', role=cls.viewer_role)

    def test_designation_crud_rbac_and_audit(self):
        factory = APIRequestFactory()
        # Viewer cannot create.
        deny_req = factory.post('/api/org-structure/designations/', {'name': 'Site Supervisor'}, format='json')
        force_authenticate(deny_req, user=self.viewer)
        self.assertEqual(DesignationListCreateView.as_view()(deny_req).status_code, 403)

        # Admin creates designation (auto-code generated).
        create_req = factory.post('/api/org-structure/designations/', {'name': 'Site Supervisor'}, format='json')
        force_authenticate(create_req, user=self.admin)
        create_resp = DesignationListCreateView.as_view()(create_req)
        self.assertEqual(create_resp.status_code, 201)
        desig_id = create_resp.data['data']['id']
        self.assertEqual(create_resp.data['data']['code'], 'SITE_SUPERVISOR')
        self.assertTrue(AuditLog.objects.filter(action='designation_created', object_id=desig_id).exists())

        # Rename via PATCH.
        patch_req = factory.patch(f'/api/org-structure/designations/{desig_id}/', {'name': 'Senior Site Supervisor'}, format='json')
        force_authenticate(patch_req, user=self.admin)
        patch_resp = DesignationDetailView.as_view()(patch_req, pk=desig_id)
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.data['data']['name'], 'Senior Site Supervisor')

        # Deactivate via DELETE.
        del_req = factory.delete(f'/api/org-structure/designations/{desig_id}/')
        force_authenticate(del_req, user=self.admin)
        del_resp = DesignationDetailView.as_view()(del_req, pk=desig_id)
        self.assertEqual(del_resp.status_code, 200)
        self.assertFalse(Designation.objects.get(pk=desig_id).is_active)

    def test_holiday_list_filters_by_state_query_param(self):
        st_a = State.objects.create(name='Stage4 State A', code='S4A')
        st_b = State.objects.create(name='Stage4 State B', code='S4B')
        Holiday.objects.create(name='S4 State A Day', date=date(2026, 8, 1), state=st_a)
        Holiday.objects.create(name='S4 State B Day', date=date(2026, 8, 2), state=st_b)

        factory = APIRequestFactory()
        req = factory.get(f'/api/holidays/?state={st_a.pk}')
        force_authenticate(req, user=self.admin)
        resp = HolidayListCreateView.as_view()(req)
        self.assertEqual(resp.status_code, 200)
        names = {h['name'] for h in resp.data['data']['holidays']}
        self.assertIn('S4 State A Day', names)
        self.assertNotIn('S4 State B Day', names)

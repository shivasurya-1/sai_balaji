"""Sai Balaji promotion: Head Office HR raises it, one Admin or SuperAdmin approval applies the new designation and the
new salary from the effective date, and the pay revision is linked to the promotion record."""
import datetime
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import OrgUnit, Position, PromotionRecord
from apps.payroll.models import EmployeeSalaryConfig
from core.access import SCOPE_COMPANY, current_seat

TODAY = datetime.date.today().isoformat()


def _api(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _company_wide(user):
    Position.objects.filter(pk=current_seat(user).pk).update(data_scope=SCOPE_COMPANY)
    return user


class PromotionApprovalTests(TestCase):
    def setUp(self):
        cache.clear()
        ho_hr_role = make_role('promo_ho_hr', permission_codenames=[
            'employees.view', 'employees.edit', 'employees.raise_action', 'payroll.view', 'payroll.edit'])
        admin_role = make_role('promo_admin', permission_codenames=[
            'employees.view', 'employees.edit', 'employees.approve', 'payroll.view', 'payroll.edit'])
        self.ho_hr = _company_wide(make_user('promo_hohr@example.com', role=ho_hr_role, employee_id='PR1', branch='B1'))
        self.admin = _company_wide(make_user('promo_admin@example.com', role=admin_role, employee_id='PR2', branch='B2'))
        self.employee = make_user('promo_emp@example.com', role=make_role('promo_employee'), employee_id='PR3',
                                  branch='B3', designation='Engineer')
        EmployeeSalaryConfig.objects.create(employee=self.employee, annual_ctc=Decimal('400000'),
                                            effective_from=datetime.date(2025, 1, 1), is_active=True)
        self.position = Position.objects.create(org_unit=OrgUnit.objects.create(name='Promo unit'), title='Senior Engineer')

    def _raise(self):
        return _api(self.ho_hr).post(f'/api/employees/{self.employee.employee_id}/action-requests/', {
            'action_type': 'promotion', 'reason': 'performance_based', 'effective_from': TODAY,
            'position': str(self.position.id), 'annual_ctc': '480000'}, format='json')

    def test_head_office_hr_cannot_change_a_designation_directly(self):
        response = _api(self.ho_hr).put(f'/api/employees/{self.employee.employee_id}/',
                                        {'position': str(self.position.id), 'effective_date': TODAY}, format='json')
        self.assertEqual(response.status_code, 403, response.content)

    def test_one_admin_approval_applies_designation_and_linked_salary(self):
        raised = self._raise()
        self.assertEqual(raised.status_code, 201, raised.content)
        request_id = raised.data['data']['id']
        self.assertEqual(_api(self.ho_hr).post(f'/api/action-requests/{request_id}/approve/', {}, format='json').status_code, 403)
        approved = _api(self.admin).post(f'/api/action-requests/{request_id}/approve/', {}, format='json')
        self.assertEqual(approved.data['data']['status'], 'applied', approved.data)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.designation, 'Senior Engineer')
        salary = EmployeeSalaryConfig.objects.get(employee=self.employee, is_active=True)
        self.assertEqual(salary.annual_ctc, Decimal('480000'))
        self.assertEqual(salary.linked_promotion, PromotionRecord.objects.get(employee=self.employee))

"""Seat data scope: standard (team / own branch), own branch, region or whole company (core.access)."""
from django.test import TestCase

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import Position, User
from apps.accounts.services_access_guards import sensitive_assignment_refusal
from apps.branch.models import Branch, City, Region, State
from core.access import (
    SCOPE_BRANCH, SCOPE_COMPANY, SCOPE_REGION, branch_names_in_scope, current_seat, employee_in_scope, employees_in_scope,
    sees_all_branches,
)

_count = [0]


def _branch(name, region=None):
    state = State.objects.get_or_create(name='Scope State', defaults=dict(code='SC'))[0]
    city = City.objects.get_or_create(name='Scope City', state=state)[0]
    return Branch.objects.create(branch_code=name[:10].upper(), branch_name=name, address='x', state=state, city=city, region=region)


def _person(branch, scope=None, manages_team=False, permissions=()):
    _count[0] += 1
    user = make_user(f'scope{_count[0]}@example.com', employee_id=f'DS{_count[0]:04d}', branch=branch.branch_name, branch_fk=branch,
                     role=make_role(f'scope_role_{_count[0]}', permission_codenames=list(permissions) or ['leave.view'],
                                    can_manage_team=manages_team))
    if scope:
        Position.objects.filter(pk=current_seat(user).pk).update(data_scope=scope)
    return user


class DataScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        south = Region.objects.create(code='SOUTH', name='South')
        cls.hyd = _branch('Scope Hyderabad', south)
        cls.wgl = _branch('Scope Warangal', south)
        cls.mum = _branch('Scope Mumbai')
        cls.at_hyd, cls.at_wgl, cls.at_mum = _person(cls.hyd), _person(cls.wgl), _person(cls.mum)

    def _visible(self, actor):
        return set(User.objects.filter(employees_in_scope(actor), pk__in=[self.at_hyd.pk, self.at_wgl.pk, self.at_mum.pk])
                   .values_list('pk', flat=True))

    def test_standard_seat_keeps_its_own_branch(self):
        actor = _person(self.hyd)
        self.assertEqual(self._visible(actor), {self.at_hyd.pk})
        self.assertFalse(sees_all_branches(actor))
        self.assertEqual(branch_names_in_scope(actor), ['Scope Hyderabad'])

    def test_region_seat_sees_every_branch_in_its_region(self):
        actor = _person(self.hyd, SCOPE_REGION)
        self.assertEqual(self._visible(actor), {self.at_hyd.pk, self.at_wgl.pk})
        self.assertTrue(employee_in_scope(actor, self.at_wgl))
        self.assertFalse(employee_in_scope(actor, self.at_mum))
        self.assertEqual(sorted(branch_names_in_scope(actor)), ['Scope Hyderabad', 'Scope Warangal'])

    def test_company_seat_sees_everyone(self):
        actor = _person(self.mum, SCOPE_COMPANY)
        self.assertTrue(sees_all_branches(actor))
        self.assertIsNone(branch_names_in_scope(actor))
        self.assertEqual(self._visible(actor), {self.at_hyd.pk, self.at_wgl.pk, self.at_mum.pk})

    def test_branch_scope_widens_a_team_manager_to_the_branch(self):
        manager = _person(self.hyd, manages_team=True)
        self.assertEqual(self._visible(manager), set())               # standard: direct reports only
        Position.objects.filter(pk=current_seat(manager).pk).update(data_scope=SCOPE_BRANCH)
        self.assertEqual(self._visible(manager), {self.at_hyd.pk})

    def test_cannot_hand_out_a_seat_wider_than_your_own(self):
        actor = _person(self.hyd, SCOPE_REGION, permissions=['org_structure.edit'])
        wider = current_seat(_person(self.mum, SCOPE_COMPANY))
        refusal = sensitive_assignment_refusal(actor, wider)
        self.assertIn('sees more of the company', refusal or '')


class CompanyScopeApprovalTests(TestCase):
    def test_company_wide_viewers_do_not_approve_but_company_hr_does(self):
        from datetime import date
        from apps.hrms.models import LeaveRequest
        from apps.hrms.views.leave_shared import _can_approve_at_stage

        branch = _branch('Scope Approvals')
        employee = _person(branch)
        leave = LeaveRequest.objects.create(employee=employee, leave_type='casual', start_date=date(2026, 12, 1),
                                            end_date=date(2026, 12, 1), total_days=1, reason='x')
        management = _person(branch, SCOPE_COMPANY, permissions=['leave.view'])
        head_office_hr = _person(branch, SCOPE_COMPANY, permissions=['leave.view', 'leave.approve'])
        self.assertFalse(_can_approve_at_stage(management, leave, 'l1'))
        self.assertFalse(_can_approve_at_stage(management, leave, 'l2'))
        self.assertTrue(_can_approve_at_stage(head_office_hr, leave, 'l2'))

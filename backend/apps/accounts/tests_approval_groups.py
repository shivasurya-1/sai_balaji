"""Approval rules per group of employees: matching, each approver kind, inform-only, fallback, pools, no self-approval."""
from __future__ import annotations

from datetime import date

from django.core.cache import cache
from django.test import TestCase

from apps.accounts.approval_groups_testkit import World
from apps.accounts.models import ApprovalGroup, Placement
from apps.accounts.services_approval_groups import approver_pool_ids, is_pool_approver, matching_group
from apps.accounts.services_request_routing import route_request


class GroupMatchingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()
        cls.w.build_groups()

    def setUp(self):
        cache.clear()

    def _group(self, user, workflow='leave') -> str:
        group, _ = matching_group(user, workflow)
        return group.name if group else ''

    def test_each_person_lands_in_the_clients_group(self):
        w = self.w
        expected = {
            w.accountant: 'Head Office department employees', w.dept_head: 'Head Office department heads',
            w.hr_exec: 'Head Office HR team', w.ho_hr: 'Head Office HR team', w.ra1: 'Regional Admins',
            w.branch_hr: 'Branch HR', w.blr_clerk: 'Regional branch employees', w.ho_pm: 'Head Office Project Managers',
            w.blr_pm: 'Branch Project Managers', w.remote_pm: 'Project Managers at sites with no branch',
            w.site_worker: 'Site employees and workers', w.pwc_engineer: 'Power Controls employees',
        }
        for user, name in expected.items():
            self.assertEqual(self._group(user), name, user.email)

    def test_a_switched_off_group_is_skipped_and_the_next_one_decides(self):
        ApprovalGroup.objects.filter(name='Head Office department heads').update(is_active=False)
        self.assertEqual(self._group(self.w.dept_head), 'Head Office department employees')

    def test_a_workflow_with_no_levels_falls_through_to_the_global_rule(self):
        self.assertEqual(self._group(self.w.accountant, 'timesheet'), '')
        self.assertEqual(route_request(self.w.accountant, 'timesheet').group_name, '')


class ApproverKindTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()
        cls.w.build_groups()

    def setUp(self):
        cache.clear()

    def test_department_head_then_head_office_hr(self):
        route = route_request(self.w.accountant, 'leave')
        self.assertEqual(route.l1, self.w.dept_head)
        self.assertIn(route.l2, (self.w.ho_hr, self.w.ho_hr_two))
        self.assertFalse(route.starts_at_l2)

    def test_department_heads_are_not_skipped_as_managers(self):
        route = route_request(self.w.dept_head, 'leave')
        self.assertFalse(route.starts_at_l2)
        self.assertIn(route.l1, (self.w.ho_hr, self.w.ho_hr_two))
        self.assertEqual(route.l2, self.w.ed)

    def test_named_seat_executive_director(self):
        self.assertEqual(route_request(self.w.ho_hr, 'leave').l1, self.w.ed)
        self.assertIsNone(route_request(self.w.ho_hr, 'leave').l2)

    def test_branch_hr_then_head_office_hr_for_corrections(self):
        route = route_request(self.w.blr_clerk, 'attendance_correction')
        self.assertEqual(route.l1, self.w.branch_hr)
        self.assertIn(route.l2, (self.w.ho_hr, self.w.ho_hr_two))

    def test_wfh_follows_the_correction_rule(self):
        self.assertEqual(route_request(self.w.blr_clerk, 'wfh').l1, self.w.branch_hr)

    def test_regional_admin_either_of_two(self):
        route = route_request(self.w.blr_clerk, 'leave')
        self.assertIn(route.l1, (self.w.ra1, self.w.ra2))
        other = self.w.ra2 if route.l1 == self.w.ra1 else self.w.ra1
        self.assertTrue(is_pool_approver(other, route.l1.pk))
        self.assertEqual(approver_pool_ids(self.w.ra1), {self.w.ra1.pk, self.w.ra2.pk})
        self.assertFalse(is_pool_approver(self.w.branch_hr, route.l1.pk))

    def test_site_project_manager_with_head_office_hr_informed(self):
        route = route_request(self.w.site_worker, 'leave')
        self.assertEqual(route.l1, self.w.ho_pm)
        self.assertIsNone(route.l2)
        self.assertEqual(set(route.informed), {self.w.ho_hr, self.w.ho_hr_two})

    def test_inform_only_never_waits(self):
        route = route_request(self.w.blr_pm, 'leave')
        self.assertIn(route.l1, (self.w.ra1, self.w.ra2))
        self.assertIsNone(route.l2)
        self.assertEqual(route.informed, [self.w.ed])

    def test_power_controls_director(self):
        route = route_request(self.w.pwc_engineer, 'leave')
        self.assertEqual((route.l1, route.l2), (self.w.director, None))
        self.assertEqual(set(route.informed), {self.w.ho_hr, self.w.ho_hr_two})
        self.assertEqual(route_request(self.w.pwc_engineer, 'attendance_correction').informed, [])


class FallbackAndSelfApprovalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()
        cls.w.build_groups()

    def setUp(self):
        cache.clear()

    def test_an_empty_seat_falls_back_to_head_office_hr(self):
        Placement.objects.filter(employee=self.w.director).update(effective_to=date(2001, 1, 1))
        self.assertIn(route_request(self.w.pwc_engineer, 'leave').l1, (self.w.ho_hr, self.w.ho_hr_two))

    def test_nobody_approves_their_own_request(self):
        # The Director's own leave: L1 is the Director seat, which is them, so Head Office HR decides instead.
        self.assertIn(route_request(self.w.director, 'leave').l1, (self.w.ho_hr, self.w.ho_hr_two))
        # Head Office HR's own correction goes to the ED; with the ED seat empty, the OTHER Head Office HR decides.
        Placement.objects.filter(employee=self.w.ed).update(effective_to=date(2001, 1, 1))
        self.assertEqual(route_request(self.w.ho_hr, 'attendance_correction').l1, self.w.ho_hr_two)
        self.assertEqual(route_request(self.w.ho_hr_two, 'attendance_correction').l1, self.w.ho_hr)

    def test_two_levels_naming_the_same_person_become_one(self):
        # A department with no head: L1 (department head) falls back to Head Office HR, the same as L2.
        Placement.objects.filter(employee=self.w.dept_head).update(effective_to=date(2001, 1, 1))
        route = route_request(self.w.accountant, 'leave')
        self.assertIn(route.l1, (self.w.ho_hr, self.w.ho_hr_two))
        self.assertIsNone(route.l2)

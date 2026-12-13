"""`setup_saibalaji` builds the production structure from the data file: no people, and running it twice adds nothing."""
from __future__ import annotations

from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.accounts import services_saibalaji_setup as setup
from apps.accounts.models import ApprovalWorkflowRule, OrgUnit, Position, User
from apps.branch.models import Branch
from apps.hrms.models import LeavePolicy
from apps.hrms.models_leave_rules import LeaveRuleSettings
from apps.hrms.models_project import Project


def _seat_total(nodes: list) -> int:
    return sum(sum(row['count'] for row in node.get('seats', [])) + _seat_total(node.get('children', [])) for node in nodes)


class SetupSaiBalajiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.data = setup.load()

    def _run(self, *args) -> str:
        out = StringIO()
        call_command('setup_saibalaji', *args, stdout=out)
        return out.getvalue()

    def test_builds_the_structure_without_any_people(self):
        people_before = User.objects.count()
        self._run()
        self.assertEqual(User.objects.count(), people_before)
        for code in (row['code'] for row in self.data['branches']):
            self.assertTrue(Branch.objects.filter(branch_code=code).exists(), code)
        self.assertEqual(Project.objects.count(), len(self.data['projects']))
        self.assertEqual(Position.objects.filter(is_active=True).count(), _seat_total(self.data['org_units']))
        self.assertFalse(Project.objects.exclude(project_manager=None).exists())     # managers are people: HR sets them

    def test_head_office_hr_seats_keep_company_scope_and_their_role(self):
        self._run()
        seats = Position.objects.filter(permission_template__name='Head Office HR')
        self.assertTrue(seats.exists())
        self.assertEqual(set(seats.values_list('data_scope', flat=True)), {'company'})
        self.assertTrue(all(seat.position_permissions.exists() for seat in seats))       # the role's rights were copied

    def test_rules_follow_the_client_decisions(self):
        self._run()
        rules = LeaveRuleSettings.objects.get()
        self.assertEqual(rules.probation_days, 200)
        self.assertEqual(rules.extra_cl_slabs, [
            {'min_present': 21, 'max_present': 26, 'days': 2}, {'min_present': 15, 'max_present': 20, 'days': 1},
        ])
        self.assertEqual(set(LeavePolicy.objects.filter(is_active=True).values_list('leave_type', flat=True)),
                         set(self.data['active_leave_types']) & set(LeavePolicy.objects.values_list('leave_type', flat=True)))
        leave = ApprovalWorkflowRule.objects.get(workflow_type='leave')
        self.assertEqual((leave.l1_approver_kind, leave.l2_approver_kind), ('project_manager', 'hr'))

    def test_running_again_creates_nothing(self):
        self._run()
        counts = (OrgUnit.objects.count(), Position.objects.count(), Project.objects.count(), Branch.objects.count())
        output = self._run()
        self.assertIn('nothing new to create', output)
        self.assertEqual(counts, (OrgUnit.objects.count(), Position.objects.count(), Project.objects.count(), Branch.objects.count()))

    def test_dry_run_saves_nothing(self):
        output = self._run('--dry-run')
        self.assertIn('Dry run', output)
        self.assertFalse(Project.objects.exists())

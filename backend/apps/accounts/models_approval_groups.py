"""
Approval rules per GROUP of employees (Settings > Approval rules > Groups).

An ApprovalGroup describes a set of employees by data only (the kind of branch they belong to, the role preset of the seat
they hold, the org unit they sit in, whether they head a unit, whether they work at a site). For each workflow (leave,
attendance correction, work from home, ...) a group has up to three ordered ApprovalGroupLevels; each level names WHO
approves (a relationship, a role preset, a named seat or a named person) and may be "inform only" (that person is told,
nobody waits for them). The first active group, by priority, that matches an employee AND has levels for the workflow wins;
with no such group the old company-wide ApprovalWorkflowRule applies unchanged.

Resolution lives in services_approval_groups.py; nothing here holds business logic.
"""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models

WORKFLOW_CHOICES = [
    ('leave',                 'Leave Request'),
    ('expense',               'Expense Claim'),
    ('attendance_correction', 'Attendance Correction'),
    ('wfh',                   'Work From Home Request'),
    ('timesheet',             'Weekly Timesheet'),
]


class ApprovalGroup(models.Model):
    BRANCH_ANY, BRANCH_HEAD_OFFICE, BRANCH_OTHER = '', 'head_office', 'other'
    BRANCH_KIND_CHOICES = [(BRANCH_ANY, 'Any branch'), (BRANCH_HEAD_OFFICE, 'Head Office'), (BRANCH_OTHER, 'Any other branch')]
    CHIEF_ANY, CHIEF_YES, CHIEF_NO = '', 'chief', 'not_chief'
    CHIEF_CHOICES = [(CHIEF_ANY, 'Anyone'), (CHIEF_YES, 'Heads a unit'), (CHIEF_NO, 'Does not head a unit')]
    SITE_ANY, SITE_AT, SITE_NOT, SITE_LISTED = '', 'at_site', 'not_at_site', 'listed_sites'
    SITE_CHOICES = [
        (SITE_ANY, 'Anyone'), (SITE_AT, 'Works at a site'), (SITE_NOT, 'Does not work at a site'),
        (SITE_LISTED, 'Works at one of the listed sites'),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name        = models.CharField(max_length=120, unique=True)
    description = models.CharField(max_length=255, blank=True)
    # Lower runs first; the first matching group with levels for the workflow decides.
    priority    = models.PositiveIntegerField(default=100)
    is_active   = models.BooleanField(default=True)
    # Matching criteria: every one that is set must hold; an empty one matches everybody.
    branch_kind    = models.CharField(max_length=15, choices=BRANCH_KIND_CHOICES, blank=True, default=BRANCH_ANY)
    branches       = models.ManyToManyField('branch.Branch', blank=True, related_name='+')
    role_templates = models.ManyToManyField('accounts.PermissionTemplate', blank=True, related_name='+')
    org_units      = models.ManyToManyField('accounts.OrgUnit', blank=True, related_name='+')
    chief_filter   = models.CharField(max_length=10, choices=CHIEF_CHOICES, blank=True, default=CHIEF_ANY)
    site_filter    = models.CharField(max_length=15, choices=SITE_CHOICES, blank=True, default=SITE_ANY)
    sites          = models.ManyToManyField('hrms.Project', blank=True, related_name='+')
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)
    updated_by  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        db_table = 'hrms_approval_groups'
        ordering = ['priority', 'name']

    def __str__(self) -> str:
        return f'{self.name} (priority {self.priority})'


class ApprovalGroupLevel(models.Model):
    KIND_REPORTING_MANAGER = 'reporting_manager'
    KIND_HR                = 'hr'
    KIND_PROJECT_MANAGER   = 'project_manager'
    KIND_PERSON            = 'person'
    KIND_DEPARTMENT_HEAD   = 'department_head'
    KIND_SEAT              = 'seat'
    KIND_ROLE_ANY          = 'role_any'
    KIND_ROLE_BRANCH       = 'role_branch'
    # Leave only: nobody decides, the request is approved the moment it is raised (e.g. the Executive Director's own leave).
    KIND_AUTO_APPROVE      = 'auto_approve'
    KIND_CHOICES = [
        (KIND_REPORTING_MANAGER, 'Reporting manager'),
        (KIND_HR,                'HR partner'),
        (KIND_PROJECT_MANAGER,   'Project manager of the site'),
        (KIND_DEPARTMENT_HEAD,   'Department head'),
        (KIND_ROLE_ANY,          'Anyone holding a role (company-wide)'),
        (KIND_ROLE_BRANCH,       "Anyone holding a role in the employee's branch"),
        (KIND_SEAT,              'Whoever holds a named seat'),
        (KIND_PERSON,            'A specific person'),
        (KIND_AUTO_APPROVE,      'No approval (approved automatically)'),
    ]

    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group      = models.ForeignKey(ApprovalGroup, on_delete=models.CASCADE, related_name='levels')
    workflow_type = models.CharField(max_length=25, choices=WORKFLOW_CHOICES)
    level      = models.PositiveSmallIntegerField(help_text='1, 2 or 3 - the order the levels run in.')
    approver_kind = models.CharField(max_length=20, choices=KIND_CHOICES)
    # Exactly one of these is used, as approver_kind says (person / seat / role_any + role_branch).
    approver_user     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    approver_position = models.ForeignKey('accounts.Position', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    approver_template = models.ForeignKey('accounts.PermissionTemplate', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    # Told about the request, never waited for, never shown an approve button.
    is_inform_only = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hrms_approval_group_levels'
        ordering = ['group', 'workflow_type', 'level']
        constraints = [
            models.UniqueConstraint(fields=['group', 'workflow_type', 'level'], name='approval_group_level_uniq'),
        ]

    def __str__(self) -> str:
        suffix = ' (inform only)' if self.is_inform_only else ''
        return f'{self.group.name} / {self.workflow_type} / L{self.level}: {self.get_approver_kind_display()}{suffix}'


class ApprovalRoutingSettings(models.Model):
    """One row. Who steps in when a group level resolves to nobody (an empty seat, a vacant role): the holders of
    `fallback_template` (the client's Head Office HR). Blank = the company's existing approver fallback route."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    fallback_template = models.ForeignKey('accounts.PermissionTemplate', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        db_table = 'hrms_approval_routing_settings'

    def __str__(self) -> str:
        return f'Approval fallback: {self.fallback_template or "company route"}'

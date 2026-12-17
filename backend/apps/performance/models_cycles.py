"""
Review settings (Phase 5) and company review cycles (Phase 6). A cycle is Admin's: Admin chooses who is in it with include /
exclude rules (whole company, branch, department, team, single person), previews the list, then launches it, which opens one
Review Case per person (ReviewCase.cycle). Everything after launch happens on those cases, exactly like an individual
review. Named CaseCycle (table performance_case_cycles) because the older Performance hub already has a ReviewCycle.
"""
import datetime
import uuid

from django.conf import settings
from django.db import models


# Owner's decision, 17 Dec 2026: no probation reviews for people already working here. Every employee loaded into the system starts
# with the status "Probation", so without this, someone who joined ten years ago was listed as overdue.
PROBATION_REVIEWS_FROM = datetime.date(2026, 12, 17)


class ReviewSettings(models.Model):
    """One row: the automation timings Admin can change (Settings › Reviews)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    probation_alert_days = models.PositiveSmallIntegerField(default=7)
    # Probation reviews are only for people who joined on or after this date.
    probation_reviews_from = models.DateField(default=PROBATION_REVIEWS_FROM)
    reminder_every_days = models.PositiveSmallIntegerField(default=2)
    reminders_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_review_settings'

    def __str__(self) -> str:
        return f'Review settings (alert {self.probation_alert_days} days before)'

    @classmethod
    def current(cls) -> 'ReviewSettings':
        row = cls.objects.order_by('created_at').first()
        return row or cls.objects.create()


CYCLE_DRAFT = 'draft'
CYCLE_LIVE = 'live'
CYCLE_PAUSED = 'paused'
CYCLE_CLOSED = 'closed'
CYCLE_STOPPED = 'stopped'
CYCLE_STATUS_CHOICES = [(CYCLE_DRAFT, 'Draft'), (CYCLE_LIVE, 'Live'), (CYCLE_PAUSED, 'Paused'), (CYCLE_CLOSED, 'Closed'),
                        (CYCLE_STOPPED, 'Stopped')]


class CaseCycle(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150)
    period_start = models.DateField()
    period_end = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=CYCLE_STATUS_CHOICES, default=CYCLE_DRAFT, db_index=True)
    exclude_probation = models.BooleanField(default=True)
    exclude_on_notice = models.BooleanField(default=True)
    joined_before = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+')
    launched_at = models.DateTimeField(null=True, blank=True)
    status_reason = models.CharField(max_length=300, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_case_cycles'
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.name} ({self.get_status_display()})'


RULE_COMPANY = 'company'
RULE_BRANCH = 'branch'
RULE_DEPARTMENT = 'department'
RULE_TEAM = 'team'
RULE_PERSON = 'person'
RULE_KIND_CHOICES = [(RULE_COMPANY, 'Whole company'), (RULE_BRANCH, 'Branch'), (RULE_DEPARTMENT, 'Department'),
                     (RULE_TEAM, 'Team'), (RULE_PERSON, 'Single person')]


class CycleScopeRule(models.Model):
    """One include / exclude rule. `value`: branch name, org-unit id, the team lead's user id, or the person's user id."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cycle = models.ForeignKey(CaseCycle, on_delete=models.CASCADE, related_name='rules')
    kind = models.CharField(max_length=12, choices=RULE_KIND_CHOICES)
    value = models.CharField(max_length=100, blank=True, default='')
    label = models.CharField(max_length=200, blank=True, default='')
    is_exclude = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_cycle_scope_rules'
        ordering = ['created_at']

    def __str__(self) -> str:
        return f'{"Exclude" if self.is_exclude else "Include"} {self.kind}: {self.label or self.value}'

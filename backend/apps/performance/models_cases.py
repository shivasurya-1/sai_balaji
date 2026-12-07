"""
Review Cases: one review of one person, run on one page and directed by Admin (docs/PERFORMANCE_REVIEW_PLAN.md).

A case collects input step by step: Admin asks a person (the employee, a manager, a branch admin, anyone), chooses which
earlier inputs that person may see and how long they have, and finally records the decision. Everything is additive: the
older appraisal models in models.py are untouched.

Who may see an input is decided in ONE place, services_case_inputs.visible_inputs(); nothing here enforces it.
"""
import uuid

from django.conf import settings
from django.db import models

# ── Case ─────────────────────────────────────────────────────────────────────
CASE_GENERAL = 'general'
CASE_PROBATION = 'probation'
CASE_CYCLE = 'cycle'
CASE_SALARY_CORRECTION = 'salary_correction'
CASE_PROMOTION = 'promotion'
CASE_TYPE_CHOICES = [
    (CASE_GENERAL, 'Individual review'),
    (CASE_PROBATION, 'Probation review'),
    (CASE_CYCLE, 'Review cycle'),
    (CASE_SALARY_CORRECTION, 'Salary correction'),
    (CASE_PROMOTION, 'Promotion'),
]
CASE_TYPE_PREFIX = {CASE_GENERAL: 'REV', CASE_PROBATION: 'PRB', CASE_CYCLE: 'CYC', CASE_SALARY_CORRECTION: 'SAL',
                    CASE_PROMOTION: 'PRM'}

CASE_OPEN = 'open'
CASE_DECIDED = 'decided'
CASE_CLOSED = 'closed'
CASE_STATUS_CHOICES = [(CASE_OPEN, 'Open'), (CASE_DECIDED, 'Decided'), (CASE_CLOSED, 'Closed')]

# The 5-point scale every input and decision uses (decision of 3 Dec 2026).
RATING_LABELS = {1: 'Needs improvement', 2: 'Partly meets', 3: 'Meets', 4: 'Exceeds', 5: 'Outstanding'}


class Questionnaire(models.Model):
    """An optional set of questions Admin can attach to an input step. `questions` is a list of
    {"id": str, "text": str, "kind": "rating" | "text" | "choice", "options": [str], "required": bool}."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, unique=True)
    description = models.CharField(max_length=300, blank=True, default='')
    questions = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_questionnaires'
        ordering = ['name']

    def __str__(self) -> str:
        return self.name


class ReviewCase(models.Model):
    """One review of one person. Opened by Admin (or, later, by an automation rule on Admin's behalf)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=20, unique=True)
    case_type = models.CharField(max_length=20, choices=CASE_TYPE_CHOICES, default=CASE_GENERAL)
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='review_cases')
    title = models.CharField(max_length=200)
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=CASE_STATUS_CHOICES, default=CASE_OPEN, db_index=True)
    due_date = models.DateField(null=True, blank=True)
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='review_cases_opened')
    opened_reason = models.CharField(max_length=200, blank=True, default='')
    closed_at = models.DateTimeField(null=True, blank=True)
    close_reason = models.CharField(max_length=300, blank=True, default='')
    # Set when the case belongs to a company review cycle (Phase 6); null for an individual or probation review.
    cycle = models.ForeignKey('performance.CaseCycle', on_delete=models.PROTECT, null=True, blank=True, related_name='cases')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_review_cases'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['employee', 'case_type', 'status'])]

    def __str__(self) -> str:
        return f'{self.number} — {self.title}'


# ── Input steps ──────────────────────────────────────────────────────────────
REQ_WAITING = 'waiting'
REQ_SUBMITTED = 'submitted'
REQ_CANCELLED = 'cancelled'
REQ_STATUS_CHOICES = [(REQ_WAITING, 'Waiting'), (REQ_SUBMITTED, 'Submitted'), (REQ_CANCELLED, 'Cancelled')]

ROLE_EMPLOYEE = 'employee'
ROLE_MANAGER = 'reporting_manager'
ROLE_MANAGERS_MANAGER = 'managers_manager'
ROLE_BRANCH_ADMIN = 'branch_admin'
ROLE_SITE_IN_CHARGE = 'site_in_charge'
ROLE_OTHER = 'other'
ROLE_CHOICES = [
    (ROLE_EMPLOYEE, 'The employee'),
    (ROLE_MANAGER, 'Reporting manager'),
    (ROLE_MANAGERS_MANAGER, "Manager's manager"),
    (ROLE_BRANCH_ADMIN, 'Branch admin'),
    (ROLE_SITE_IN_CHARGE, 'Site in-charge'),
    (ROLE_OTHER, 'Someone else'),
]


class InputRequest(models.Model):
    """One step: one person asked for their input on a case. Steps sent together share `step_no` (answered in parallel)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey(ReviewCase, on_delete=models.CASCADE, related_name='requests')
    step_no = models.PositiveSmallIntegerField()
    person = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='review_input_requests')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_OTHER)
    # The questions as they were when the step was sent (a later edit of the questionnaire never changes a sent step).
    questions = models.JSONField(default=list, blank=True)
    ask_rating = models.BooleanField(default=True)
    due_date = models.DateField()
    status = models.CharField(max_length=10, choices=REQ_STATUS_CHOICES, default=REQ_WAITING, db_index=True)
    answers = models.JSONField(default=dict, blank=True)
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    comment = models.TextField(blank=True, default='')
    submitted_at = models.DateTimeField(null=True, blank=True)
    reminded_at = models.DateTimeField(null=True, blank=True)  # last automatic reminder (Phase 10)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_case_input_requests'
        ordering = ['step_no', 'created_at']

    def __str__(self) -> str:
        return f'{self.case.number} step {self.step_no}: {self.person_id} ({self.status})'


class InputShare(models.Model):
    """Admin let the person of `request` see the earlier input `source`, optionally without its author's name."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.ForeignKey(InputRequest, on_delete=models.CASCADE, related_name='shares_received')
    source = models.ForeignKey(InputRequest, on_delete=models.CASCADE, related_name='shared_to')
    hide_author = models.BooleanField(default=False)
    shared_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_case_input_shares'
        constraints = [models.UniqueConstraint(fields=['request', 'source'], name='case_input_share_once')]

    def __str__(self) -> str:
        return f'{self.source_id} shared with {self.request_id}'


class InputView(models.Model):
    """Someone other than its author looked at a submitted input (confidentiality audit)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.ForeignKey(InputRequest, on_delete=models.CASCADE, related_name='views')
    viewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_case_input_views'

    def __str__(self) -> str:
        return f'{self.viewer_id} viewed {self.source_id}'


# ── Decision and timeline ────────────────────────────────────────────────────
OUTCOME_RECORDED = 'recorded'
OUTCOME_CONFIRM = 'confirm'
OUTCOME_EXTEND = 'extend'
OUTCOME_NOT_CONFIRM = 'not_confirm'
OUTCOME_PAY_CHANGE = 'pay_change'
OUTCOME_PROMOTE = 'promote'
OUTCOME_NO_CHANGE = 'no_change'
OUTCOME_CHOICES = [
    (OUTCOME_RECORDED, 'Decision recorded'),
    (OUTCOME_CONFIRM, 'Confirmed'),
    (OUTCOME_EXTEND, 'Probation extended'),
    (OUTCOME_NOT_CONFIRM, 'Not confirmed'),
    (OUTCOME_PAY_CHANGE, 'Pay change'),
    (OUTCOME_PROMOTE, 'Promotion'),
    (OUTCOME_NO_CHANGE, 'No change'),
]


class CaseDecision(models.Model):
    """Admin's final decision. Later phases add outcomes that are applied (confirmation, pay change …) via `payload`."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.OneToOneField(ReviewCase, on_delete=models.CASCADE, related_name='decision')
    outcome = models.CharField(max_length=20, choices=OUTCOME_CHOICES, default=OUTCOME_RECORDED)
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    note = models.TextField(blank=True, default='')
    effective_date = models.DateField(null=True, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+')
    decided_at = models.DateTimeField()
    # Phase 8: Admin shares the result with the employee, who then acknowledges it.
    shared_at = models.DateTimeField(null=True, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_case_decisions'

    def __str__(self) -> str:
        return f'{self.case.number}: {self.outcome}'


EVENT_KINDS = ['opened', 'input_requested', 'input_submitted', 'input_cancelled', 'decided', 'closed']


class CaseEvent(models.Model):
    """The case timeline: every action, who did it and when."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey(ReviewCase, on_delete=models.CASCADE, related_name='events')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    kind = models.CharField(max_length=30)
    text = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'performance_case_events'
        ordering = ['created_at']

    def __str__(self) -> str:
        return f'{self.case_id} {self.kind}'

"""Sai Balaji's three-level document approval: Branch Admin, then Admin, then SuperAdmin (services_document_approval)."""
import uuid

from django.db import models


class DocumentApprovalStep(models.Model):
    """One decision on an employee document: a level passed, or the document sent back for correction."""

    DECISION_APPROVED = 'approved'
    DECISION_SENT_BACK = 'sent_back'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey('accounts.EmployeeDocument', on_delete=models.CASCADE, related_name='approval_steps')
    level = models.PositiveSmallIntegerField(help_text='1 Branch Admin, 2 Admin, 3 SuperAdmin.')
    decision = models.CharField(max_length=20, help_text="'approved' or 'sent_back'.")
    actor = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, related_name='+')
    note = models.CharField(max_length=500, blank=True, default='')
    # A send-back starts the chain again; steps from an earlier round stay as history but no longer count.
    is_current = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accounts_document_approval_steps'
        ordering = ['created_at']

    def __str__(self) -> str:
        return f'Document {self.document_id} level {self.level} {self.decision}'

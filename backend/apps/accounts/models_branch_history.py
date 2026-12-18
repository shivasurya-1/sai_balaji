"""
Which master branch an employee belonged to, and from when (Sai Balaji, 17 Dec 2026: Branch transfer by Head Office HR).

User.branch / User.branch_fk say where someone belongs TODAY; this table keeps the dated history so an earlier month still
belongs to the earlier branch (payroll pays a whole period from the branch held on its last day). Rows are written only by
services_branch_transfer; dates are inclusive and a null effective_to means "still current". An employee with no rows has
never been transferred: their branch has always been User.branch_fk.
"""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class EmployeeBranchHistory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='branch_history')
    branch = models.ForeignKey('branch.Branch', on_delete=models.PROTECT, related_name='+')
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    # The Branch transfer action that opened this row (blank for the row recording where the person was before it).
    employment_action = models.ForeignKey('accounts.EmploymentAction', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hrms_employee_branch_history'
        ordering = ['employee', '-effective_from']
        indexes = [models.Index(fields=['employee', 'effective_from'])]

    def __str__(self) -> str:
        return f'{self.employee_id} @ {self.branch_id} ({self.effective_from} - {self.effective_to or "present"})'

"""Extra punch locations (Sai Balaji, 17 Dec 2026).

Each person has ONE master branch (User.branch_fk: payroll and statutory rules follow it). HR may list other branches and/or
project sites where the person may also punch on a biometric device. A device punch is accepted at the master branch, at
the person's current site (ProjectSiteAssignment) or at any location listed here (attendance.services_device_push)."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class EmployeePunchLocation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='punch_locations')
    # Exactly one of branch / project is set: a branch means that branch's own devices (not its project sites' devices);
    # a project means the devices registered at that site.
    branch = models.ForeignKey('branch.Branch', on_delete=models.CASCADE, null=True, blank=True, related_name='+')
    project = models.ForeignKey('hrms.Project', on_delete=models.CASCADE, null=True, blank=True, related_name='+')
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hrms_employee_punch_locations'
        ordering = ['created_at']
        constraints = [
            models.CheckConstraint(
                condition=(Q(branch__isnull=False) & Q(project__isnull=True)) | (Q(branch__isnull=True) & Q(project__isnull=False)),
                name='punch_location_branch_xor_project',
            ),
            models.UniqueConstraint(fields=['employee', 'branch'], condition=Q(branch__isnull=False),
                                    name='uniq_punch_location_branch'),
            models.UniqueConstraint(fields=['employee', 'project'], condition=Q(project__isnull=False),
                                    name='uniq_punch_location_project'),
        ]

    def __str__(self):
        return f'{self.employee_id} @ {self.branch_id or self.project_id}'

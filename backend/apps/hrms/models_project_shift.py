"""Shifts at a project site (requirements 3.3: project-wise shifts with start/end times, assigning workers to shifts,
and seeing who is available)."""
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class ProjectShift(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey('hrms.Project', on_delete=models.CASCADE, related_name='shifts')
    name = models.CharField(max_length=100)
    start_time = models.TimeField()
    end_time = models.TimeField(help_text='Earlier than start_time for a shift that runs past midnight.')
    workers_needed = models.PositiveSmallIntegerField(default=0, help_text='How many workers the shift needs (0 = not set).')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hrms_project_shifts'
        ordering = ['start_time', 'name']
        constraints = [models.UniqueConstraint(fields=['project', 'name'], name='project_shift_name_unique')]

    def __str__(self):
        return f'{self.name} ({self.start_time:%H:%M}-{self.end_time:%H:%M})'


class ProjectShiftAssignment(models.Model):
    """One worker on one shift from `effective_from` until `effective_to` (inclusive; blank = still on it)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shift = models.ForeignKey(ProjectShift, on_delete=models.PROTECT, related_name='assignments')
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='shift_assignments')
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hrms_project_shift_assignments'
        ordering = ['-effective_from']
        constraints = [
            models.UniqueConstraint(fields=['employee'], condition=Q(effective_to__isnull=True), name='shift_assign_one_open_per_employee'),
            models.CheckConstraint(condition=Q(effective_to__isnull=True) | Q(effective_to__gte=models.F('effective_from')),
                                   name='shift_assign_to_not_before_from'),
        ]

    def __str__(self):
        return f'{self.employee_id} on {self.shift_id} from {self.effective_from}'

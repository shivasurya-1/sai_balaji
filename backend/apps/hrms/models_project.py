"""
Projects (sites) and who works at them. Managed inside this app: Admin adds a project under a branch, sets its site
location and geofence, names its Project Manager, and assigns workers to it.

A worker is at exactly one project at a time. ProjectSiteAssignment rows are never edited to move someone: a transfer
closes the current row the day before the new one starts, so the full history of who worked where stays on record.
Project-wise shifts, attendance and the first level of leave approval follow the worker's current project.
"""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Project(models.Model):
    STATUS_ACTIVE = 'active'
    STATUS_ON_HOLD = 'on_hold'
    STATUS_COMPLETED = 'completed'
    # Allowed values are checked by ProjectSerializer (house rule: no new model `choices=` lists).
    STATUSES = (STATUS_ACTIVE, STATUS_ON_HOLD, STATUS_COMPLETED)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=200)
    branch = models.ForeignKey('branch.Branch', on_delete=models.PROTECT, related_name='projects')
    site_address = models.TextField(blank=True, default='')
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    project_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='managed_projects',
    )
    status = models.CharField(max_length=20, default=STATUS_ACTIVE, db_index=True)

    # Geofence for mobile punch-in at this site: a punch is accepted only inside the radius around these coordinates.
    latitude = models.DecimalField(max_digits=12, decimal_places=8, null=True, blank=True)
    longitude = models.DecimalField(max_digits=12, decimal_places=8, null=True, blank=True)
    geofence_radius_meters = models.PositiveIntegerField(default=200)
    geofencing_enabled = models.BooleanField(default=False)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hrms_projects'
        ordering = ['name']
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gte=models.F('start_date')),
                name='project_end_not_before_start',
            ),
            models.CheckConstraint(
                condition=Q(geofencing_enabled=False) | (Q(latitude__isnull=False) & Q(longitude__isnull=False)),
                name='project_geofence_needs_coordinates',
            ),
        ]

    def __str__(self):
        return f'{self.code} - {self.name}'


class ProjectSiteAssignment(models.Model):
    """One worker at one project from `effective_from` until `effective_to` (inclusive; blank = still there)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name='site_assignments')
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='site_assignments')
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True, default='')
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hrms_project_site_assignments'
        ordering = ['-effective_from']
        indexes = [models.Index(fields=['project', 'effective_to'], name='site_assign_project_open_idx')]
        constraints = [
            # At most one open assignment per worker: a worker is never at two sites at once.
            models.UniqueConstraint(
                fields=['employee'], condition=Q(effective_to__isnull=True), name='site_assign_one_open_per_employee',
            ),
            models.CheckConstraint(
                condition=Q(effective_to__isnull=True) | Q(effective_to__gte=models.F('effective_from')),
                name='site_assign_to_not_before_from',
            ),
        ]

    def __str__(self):
        return f'{self.employee_id} @ {self.project_id} from {self.effective_from}'

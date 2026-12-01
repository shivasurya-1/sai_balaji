import uuid

from django.conf import settings
from django.db import models


class PermissionTemplate(models.Model):
    """A role preset (e.g. "Branch Admin", "Head Office HR"): a named permission bundle applied to any number of
    Positions. Applying it LINKS the seat to it (Position.permission_template), so SuperAdmin can change what a role may
    do in one place: editing the preset re-applies it to every linked seat, logs the holders out so they pick up the
    change, and is audit-logged. Access still follows each seat's own stored permissions, which is what has_perm reads;
    the link only decides when they are rewritten. Editing a seat by hand unlinks it, so a custom seat is never
    overwritten by a later preset change."""
    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name        = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    permissions = models.ManyToManyField('accounts.Permission', blank=True, related_name='templates')
    can_manage_team   = models.BooleanField(default=False)
    can_manage_branch = models.BooleanField(default=False)
    data_scope = models.CharField(max_length=10, default='default', help_text='Copied to linked seats (see Position.data_scope).')
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)
    created_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )

    class Meta:
        db_table = 'hrms_permission_templates'
        ordering = ['name']

    def __str__(self) -> str:
        return self.name

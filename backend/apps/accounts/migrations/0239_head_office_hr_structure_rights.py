"""
Head Office HR controls the company structure: it can see the org chart, add and edit units and seats (and place people in
them), see the branches, and assign or move workers between project sites.

The client runs everything centrally from Head Office HR (the PDF: "Manage HR and branches"). The preset set-up in
permissions_registry never changes an existing preset, so this adds the rights to the existing 'Head Office HR' preset
and to every seat still linked to it. Only adds: nothing is taken away, and a seat an admin has unlinked is left alone.
A fresh installation gets the same rights from DEFAULT_PERMISSION_TEMPLATES.
"""
from django.db import migrations

TEMPLATE_NAME = 'Head Office HR'
CODENAMES = ['org_chart.view', 'org_structure.create', 'org_structure.edit', 'branches.view', 'projects.manage']


def grant(apps, schema_editor):
    PermissionTemplate = apps.get_model('accounts', 'PermissionTemplate')
    Permission = apps.get_model('accounts', 'Permission')
    PositionPermission = apps.get_model('accounts', 'PositionPermission')
    Position = apps.get_model('accounts', 'Position')
    template = PermissionTemplate.objects.filter(name=TEMPLATE_NAME).first()
    if template is None:
        return
    permissions = list(Permission.objects.filter(codename__in=CODENAMES))
    template.permissions.add(*permissions)
    for position in Position.objects.filter(permission_template=template):
        for permission in permissions:
            PositionPermission.objects.get_or_create(position=position, permission=permission)


def revoke(apps, schema_editor):
    PermissionTemplate = apps.get_model('accounts', 'PermissionTemplate')
    Permission = apps.get_model('accounts', 'Permission')
    PositionPermission = apps.get_model('accounts', 'PositionPermission')
    template = PermissionTemplate.objects.filter(name=TEMPLATE_NAME).first()
    if template is None:
        return
    permissions = list(Permission.objects.filter(codename__in=CODENAMES))
    template.permissions.remove(*permissions)
    PositionPermission.objects.filter(position__permission_template=template, permission__in=permissions).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0238_backfill_position_designations'),
    ]

    operations = [
        migrations.RunPython(grant, revoke),
    ]

"""
Admin decides pay changes and promotions in a review; the review raises them as Personnel Actions with Admin as the maker, and
a second person approves them on that action's own route (maker-checker). Raising needs employees.raise_action, which the
"Admin" template did not hold. This gives it to that template and to every seat linked to it today (a template never changes
on its own after it exists, hence this one-off). Idempotent; nothing else is changed.
"""
from django.db import migrations

CODENAME = 'employees.raise_action'


def forward(apps, schema_editor):
    Permission = apps.get_model('accounts', 'Permission')
    PermissionTemplate = apps.get_model('accounts', 'PermissionTemplate')
    Position = apps.get_model('accounts', 'Position')
    PositionPermission = apps.get_model('accounts', 'PositionPermission')

    permission, _ = Permission.objects.get_or_create(codename=CODENAME, defaults={'module': 'employees', 'action': 'raise_action'})
    template = PermissionTemplate.objects.filter(name='Admin').first()
    if template is None:
        return
    template.permissions.add(permission)
    for position in Position.objects.filter(permission_template=template):
        PositionPermission.objects.get_or_create(position=position, permission=permission)


class Migration(migrations.Migration):

    dependencies = [
        ('performance', '0012_review_case_pay_outcomes'),
    ]

    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]

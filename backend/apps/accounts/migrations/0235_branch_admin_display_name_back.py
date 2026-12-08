# Sai Balaji calls these "Branches", not "Company Codes": undo migration 0135's display-name change.
# Label only. Matched by can_manage_branch=True and the exact seeded name, so a role the company renamed itself is left alone.
from django.db import migrations

OLD_DISPLAY_NAME = 'Company Code Admin'
NEW_DISPLAY_NAME = 'Branch Admin'


def rename_forward(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    Role.objects.using(schema_editor.connection.alias).filter(
        can_manage_branch=True, display_name=OLD_DISPLAY_NAME,
    ).update(display_name=NEW_DISPLAY_NAME)


def rename_backward(apps, schema_editor):
    Role = apps.get_model('accounts', 'Role')
    Role.objects.using(schema_editor.connection.alias).filter(
        can_manage_branch=True, display_name=NEW_DISPLAY_NAME,
    ).update(display_name=OLD_DISPLAY_NAME)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0234_probation_end_override'),
    ]

    operations = [
        migrations.RunPython(rename_forward, rename_backward),
    ]

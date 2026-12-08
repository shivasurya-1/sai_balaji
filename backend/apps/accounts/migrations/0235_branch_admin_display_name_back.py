# Intentionally does nothing. It once tried to rename the "Company Code Admin" role back to "Branch Admin",
# but the Role model was deleted in 0196_remove_roles, so there is nothing left to rename.
# Kept so the migration graph stays the same on databases that already list it.
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0234_probation_end_override'),
    ]

    operations = [migrations.RunPython(migrations.RunPython.noop, migrations.RunPython.noop)]

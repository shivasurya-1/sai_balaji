"""Sai Balaji (17 Dec 2026): Expense claims, Weekly timesheets and Referrals are not used. Switched off for the whole
installation; Admin switches any of them back on in Settings > Modules. A toggle someone already saved is left alone."""
from django.db import migrations

UNUSED_MODULES = ('expenses', 'timesheets', 'referrals')


def switch_off(apps, schema_editor):
    ModuleToggle = apps.get_model('platform_core', 'ModuleToggle')
    for module in UNUSED_MODULES:
        ModuleToggle.objects.get_or_create(module=module, legal_entity=None, defaults={'enabled': False})


def switch_back_on(apps, schema_editor):
    ModuleToggle = apps.get_model('platform_core', 'ModuleToggle')
    ModuleToggle.objects.filter(module__in=UNUSED_MODULES, legal_entity=None).update(enabled=True)


class Migration(migrations.Migration):

    dependencies = [
        ('platform_core', '0024_module_toggle_installation_wide'),
    ]

    operations = [
        migrations.RunPython(switch_off, switch_back_on),
    ]

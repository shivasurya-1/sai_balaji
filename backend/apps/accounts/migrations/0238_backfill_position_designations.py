import re

from django.db import migrations


def _slug_code(name):
    cleaned = re.sub(r'[^A-Za-z0-9]+', '_', (name or '').strip().upper()).strip('_')
    return (cleaned or 'DESIG')[:50]


def _designation_for(Designation, name, cache):
    """The master Designation with this name (case ignored), added with a free code when it does not exist yet."""
    key = name.strip().lower()
    if key in cache:
        return cache[key]
    found = Designation.objects.filter(name__iexact=name.strip()).order_by('-is_active', 'created_at').first()
    if found is None:
        base = _slug_code(name)
        code, suffix = base, 2
        while Designation.objects.filter(code__iexact=code).exists():
            tail = f'_{suffix}'
            code, suffix = base[:50 - len(tail)] + tail, suffix + 1
        found, _ = Designation.objects.get_or_create(code=code, defaults={'name': name.strip()[:150]})
    cache[key] = found
    return found


def link_positions_to_designations(apps, schema_editor):
    """Each seat without a Designation gets the one matching its job template's name, else its title. Designation names
    employees already carry are added to the master list too, so leave rules and salary structures can pick them.
    Names are unchanged (only matched), so no employee's designation text changes here."""
    Designation = apps.get_model('accounts', 'Designation')
    Position = apps.get_model('accounts', 'Position')
    User = apps.get_model('accounts', 'User')
    cache = {}
    for position in Position.objects.filter(designation_ref__isnull=True).select_related('job_template'):
        name = (position.job_template.name if position.job_template_id else position.title or '').strip()
        if name:
            position.designation_ref = _designation_for(Designation, name, cache)
            position.save(update_fields=['designation_ref'])
    for name in User.objects.exclude(designation='').values_list('designation', flat=True).distinct():
        if name.strip():
            _designation_for(Designation, name, cache)


class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0237_employee_code_series_multiple_ranges'),
    ]

    operations = [
        migrations.RunPython(link_positions_to_designations, migrations.RunPython.noop),
    ]

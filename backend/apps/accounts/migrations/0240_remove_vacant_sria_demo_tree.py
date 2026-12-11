"""
Remove the SRIA demo organisation that migration 0116 seeded (43 units, 223 vacant seats) and the designations migration
0238 derived from those seats. Every new Sai Balaji installation showed this other company's org chart and designation
list, and HR picked SRIA seats by mistake.

Safe by construction:
- Nothing is removed if anyone was EVER placed in an SRIA seat (current or past placement): that is real history, and
  the migration only logs that it skipped.
- A designation is removed only if it was attached to an SRIA seat AND nothing else uses it: no remaining seat, no
  employee's designation, no leave policy and no salary structure names it.
Reversing this migration does not recreate the demo data (re-run 0116 by hand if it is ever needed).
"""
import logging

from django.db import migrations

logger = logging.getLogger(__name__)
ROOT_NAME = 'SRIA'


def _tree(OrgUnit, root):
    levels, frontier = [[root.pk]], [root.pk]
    while frontier:
        frontier = list(OrgUnit.objects.filter(parent_id__in=frontier).values_list('pk', flat=True))
        if frontier:
            levels.append(frontier)
    return [pk for level in reversed(levels) for pk in level]  # leaf-first


def _names_in_use(apps):
    User = apps.get_model('accounts', 'User')
    LeavePolicy = apps.get_model('hrms', 'LeavePolicy')
    SalaryStructure = apps.get_model('payroll', 'SalaryStructure')
    names = {n.strip().lower() for n in User.objects.exclude(designation='').values_list('designation', flat=True)}
    for values in LeavePolicy.objects.values_list('applicable_designations', flat=True):
        names |= {str(v).strip().lower() for v in (values or [])}
    for values in SalaryStructure.objects.values_list('designations', flat=True):
        names |= {str(v).strip().lower() for v in (values or [])}
    return names


def remove_sria(apps, schema_editor):
    OrgUnit = apps.get_model('accounts', 'OrgUnit')
    Position = apps.get_model('accounts', 'Position')
    Placement = apps.get_model('accounts', 'Placement')
    Designation = apps.get_model('accounts', 'Designation')
    root = OrgUnit.objects.filter(name=ROOT_NAME, parent=None).first()
    if root is None:
        return
    unit_ids = _tree(OrgUnit, root)
    seats = Position.objects.filter(org_unit_id__in=unit_ids)
    if Placement.objects.filter(position__in=seats).exists():
        logger.warning('SRIA org tree kept: someone has been placed in one of its seats.')
        return
    designation_ids = set(seats.exclude(designation_ref=None).values_list('designation_ref_id', flat=True))
    seat_count = seats.count()
    seats.delete()
    for pk in unit_ids:
        OrgUnit.objects.filter(pk=pk).delete()
    in_use = _names_in_use(apps)
    still_on_seats = set(Position.objects.exclude(designation_ref=None).values_list('designation_ref_id', flat=True))
    removable = [d.pk for d in Designation.objects.filter(pk__in=designation_ids - still_on_seats)
                 if d.name.strip().lower() not in in_use]
    Designation.objects.filter(pk__in=removable).delete()
    logger.info('Removed SRIA demo tree: %s units, %s seats, %s designations', len(unit_ids), seat_count, len(removable))


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0239_head_office_hr_structure_rights'),
        ('hrms', '0062_expense_paid_separately'),
        ('payroll', '0054_tax_year_surcharge_and_audit'),
    ]

    operations = [
        migrations.RunPython(remove_sria, migrations.RunPython.noop),
    ]

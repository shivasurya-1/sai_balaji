"""
Remove the parts of the Sai Balaji structure the client dropped on 18 Dec 2026, on a server where an older
`setup_saibalaji` already created them (setup_saibalaji only ever adds, so it cannot take them away):

- MEP LLP Hyderabad: its departments and seats are deleted, its sites move to SSBE Head Office, the branch is set inactive
- the "Branch Manager" seats in Bengaluru, Mumbai and Pune
- Mumbai keeps one Regional Admin (own branch); its Branch HR covers the Maharashtra region (Mumbai and Pune)
- a Pune Branch HR seat, if one was made (Mumbai's Branch HR covers Pune)

Only VACANT seats are removed: if anyone holds one of these seats, or anyone's master branch is MEP, it stops and changes
nothing, so a person is never left without a seat.

    python manage.py prune_saibalaji_structure            # shows what it would do, saves nothing
    python manage.py prune_saibalaji_structure --apply    # does it
"""
from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

MEP_CODE, MEP_UNIT, HEAD_OFFICE_CODE = 'MEP-HYD', 'MEP LLP Hyderabad', 'SSBE-HO'


def _unit_tree(root) -> list:
    """The unit and everything under it, parents first."""
    from apps.accounts.models import OrgUnit

    units, frontier = [root], [root]
    while frontier:
        frontier = list(OrgUnit.objects.filter(parent__in=frontier))
        units += frontier
    return units


def _holders(seats):
    from apps.accounts.models import User
    from core.access import _covers_today

    return User.objects.filter(_covers_today('placements__'), placements__position__in=seats).distinct()


class Command(BaseCommand):
    help = 'Remove MEP LLP and the Branch Manager seats (vacant only). Dry run unless --apply.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Make the changes (default: only report them).')

    def handle(self, *args, **options):
        from apps.accounts.models import OrgUnit, Position, User
        from apps.branch.models import Branch
        from apps.hrms.models_project import Project

        mep = Branch.objects.filter(branch_code=MEP_CODE).first()
        mep_root = OrgUnit.objects.filter(name=MEP_UNIT).first()
        units = _unit_tree(mep_root) if mep_root else []
        mep_seats = Position.objects.filter(org_unit__in=units)
        managers = Position.objects.filter(title='Branch Manager', branch__branch_code__in=['BLR', 'MUM', 'PUN'])
        mumbai_ra = Position.objects.filter(branch__branch_code='MUM', title__in=['Regional Admin', 'Regional Admin - Maharashtra'])
        pune_hr = Position.objects.filter(branch__branch_code='PUN', title='Branch HR')
        sites = Project.objects.filter(branch=mep) if mep else Project.objects.none()

        busy = list(_holders(mep_seats | managers | pune_hr).values_list('email', flat=True))
        on_mep = User.objects.filter(branch_fk=mep).count() if mep else 0
        self.stdout.write(f'MEP branch: {"found" if mep else "not present"} | people with MEP as master branch: {on_mep}')
        self.stdout.write(f'MEP units: {len(units)} | MEP seats: {mep_seats.count()} | MEP sites to move to Head Office: {sites.count()}')
        self.stdout.write(f'Branch Manager seats: {managers.count()} | Mumbai Regional Admin seats: {mumbai_ra.count()} | '
                          f'Pune Branch HR seats: {pune_hr.count()}')
        if busy or on_mep:
            raise CommandError(f'Stopped, nothing changed: {len(busy)} filled seat(s) and {on_mep} person(s) on MEP. '
                               'Move those people first.')
        if not options['apply']:
            self.stdout.write(self.style.WARNING('Dry run: nothing was changed. Run again with --apply.'))
            return
        with transaction.atomic():
            if sites.exists():
                sites.update(branch=Branch.objects.get(branch_code=HEAD_OFFICE_CODE))
            managers.delete()
            pune_hr.delete()
            if mumbai_ra.count() > 1:   # keep one: the filled one if any, else the oldest
                keep = mumbai_ra.filter(placements__isnull=False).first() or mumbai_ra.order_by('created_at').first()
                mumbai_ra.exclude(pk=keep.pk).filter(placements__isnull=True).delete()
            Position.objects.filter(branch__branch_code='MUM', title__in=['Regional Admin', 'Regional Admin - Maharashtra']).update(
                title='Regional Admin', data_scope='branch')
            Position.objects.filter(branch__branch_code='MUM', title='Branch HR').update(data_scope='region')
            mep_seats.delete()
            for unit in reversed(units):   # children first: the parent link is protected
                OrgUnit.objects.filter(pk=unit.pk).delete()
            if mep:
                mep.status = Branch.STATUS_INACTIVE
                mep.save(update_fields=['status'])
        self.stdout.write(self.style.SUCCESS('Done. Now run: python manage.py setup_saibalaji (adds the Pune Regional Admin '
                                             'seat and the ED "no approval" rule if missing).'))

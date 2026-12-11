"""
Management command: seed_saibalaji_branches

DEMO DATA ONLY: for a development database, never a live client installation. Completes the Sai Balaji demo company built
by `seed_saibalaji_demo` (the Hyderabad roster) with the rest of the group:
  1. company profile, the Bengaluru / Mumbai / Pune branches (Visakhapatnam and Gurugram are Head Office project sites) and the Power Control LLP unit with
     their departments (through `seed_company_structure` and seed_data/saibalaji_setup.json);
  2. a region per state;
  3. seats and invented staff per branch (seed_data/saibalaji_branches_demo.json), with salary, weekly off and managers.
     Head Office HR and Admin seats sit only in SSBE Head Office with company-wide scope: payroll for every branch is
     run centrally from Hyderabad; branch heads get the Branch Admin preset, which has no payroll rights;
  4. projects as LOCATIONS: every ongoing project of the client's list is an org unit under its branch's "Projects", with a
     site crew whose engineers follow the project's scope (Electrical, HVAC, PHE, FF); completed projects and the public
     portfolio (saibalajiinfra.com) are project records. Only invented people are placed at real projects;
  5. with --remove-sria, the vacant SRIA demo org tree (refused if anyone was ever placed in it).

Run:  python manage.py seed_saibalaji_branches --confirm-demo-server [--reset] [--remove-sria] [--actor-email EMAIL] [--password PW]
      python manage.py seed_saibalaji_branches --dry-run
--reset first removes what an earlier run made (people coded SB-<branch><nnn>, their seats and units, the seeded projects).
"""
import secrets
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts import demo_saibalaji as sb
from apps.accounts import demo_saibalaji_branches as builders
from apps.accounts import demo_saibalaji_sites as sites
from apps.accounts.models import User
from apps.attendance.models import WeeklyDayPolicy
from apps.branch.models import Branch
from apps.hrms.models_project import Project

SETUP_FILE = Path(builders.__file__).resolve().parent / 'seed_data' / 'saibalaji_setup.json'
SCOPE_BY_PRESET = {'Branch Admin': 'branch', 'Regional Admin': 'region', 'Head Office HR': 'company', 'Admin': 'company'}


class Command(BaseCommand):
    help = 'Add the Sai Balaji branches, departments, project sites and invented staff (dev databases only).'

    def add_arguments(self, parser):
        parser.add_argument('--confirm-demo-server', action='store_true', help='Required: this writes demo people.')
        parser.add_argument('--dry-run', action='store_true', help='Show the structure that would be created and the SRIA size.')
        parser.add_argument('--reset', action='store_true', help='First remove what an earlier run of this seed made.')
        parser.add_argument('--remove-sria', action='store_true', help='Also delete the vacant SRIA demo org tree.')
        parser.add_argument('--actor-email', help='Superuser recorded as the actor (default: the first active superuser).')
        parser.add_argument('--password', help='Login password for people created now (default: random, printed once).')

    def handle(self, *args, **options):
        spec = builders.load_spec()
        if options['dry_run']:
            call_command('seed_company_structure', file=str(SETUP_FILE), dry_run=True, stdout=self.stdout)
            units, positions = builders.sria_tree()
            self.stdout.write(f'SRIA tree: {len(units)} units, {len(positions)} positions (removed only with --remove-sria).')
            return
        if not options['confirm_demo_server']:
            raise CommandError('Refusing to write without --confirm-demo-server.')
        actor = self._actor(options['actor_email'])
        self.password = options['password'] or secrets.token_urlsafe(10)
        if options['reset']:
            self.stdout.write(f'Reset: {sites.reset(spec)}')
        call_command('seed_company_structure', file=str(SETUP_FILE), actor_email=actor.email, stdout=self.stdout)
        builders.ensure_regions(spec)
        if options['remove_sria']:
            self._remove_sria()
        with mock.patch('apps.accounts.utils.send_template_email'):
            created = sum(self._branch(name, branch_spec, spec, actor) for name, branch_spec in spec['branches'].items())
        message = f'Done. People created now: {created}.'
        if created:
            message += f' Their login password: {self.password}'
        self.stdout.write(self.style.SUCCESS(message))

    def _actor(self, email):
        query = User.objects.filter(is_active=True, is_superuser=True)
        actor = query.filter(email__iexact=email).first() if email else query.first()
        if actor is None:
            raise CommandError('No active superuser found to act as.')
        return actor

    def _remove_sria(self):
        try:
            with transaction.atomic():
                units, positions = builders.remove_sria()
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f'Removed SRIA demo tree: {units} units, {positions} positions.')

    @transaction.atomic
    def _branch(self, name: str, branch_spec: dict, spec: dict, actor) -> int:
        branch = Branch.objects.select_related('city').get(branch_name=name)
        root = builders.branch_unit(name, branch_spec.get('unit'))
        current = sites.ongoing(spec, name)
        sites.ensure_site_units(root, current)
        rows = (spec['plans'][branch_spec['plan']] + spec['plans'].get(branch_spec.get('extra_plan', ''), [])
                + sites.site_rows(current, spec['site_crew']))
        people, created = self._staff(branch, root, rows, branch_spec)
        sites.set_site_managers(people)
        prefix = branch_spec['project_prefix']
        ongoing_names = {item['name'] for item in current}
        site_projects = {n: p for n, p in sites.ensure_current_projects(spec, branch, prefix, actor).items() if n in ongoing_names}
        for user, row in people:  # the site in-charge manages the project
            project = site_projects.get(sites.project_of(row[1]) or '')
            if project is not None and row[2] == 'Project Manager':
                Project.objects.filter(pk=project.pk).update(project_manager=user)
        portfolio = builders.ensure_portfolio_projects(branch, prefix, spec['portfolio_projects'].get(name, []), actor)
        assigned = sites.assign_sites(people, site_projects, portfolio, actor)
        self.stdout.write(f'{name}: {len(people)} people ({created} new), {len(site_projects)} active sites in the org chart, '
                          f'{len(portfolio)} portfolio projects, {assigned} site assignments')
        return created

    def _staff(self, branch, root, rows: list, branch_spec: dict) -> tuple[list, int]:
        names = builders.NamePicker(builders.load_spec()['names'])
        structure = sb.ensure_structures()['with_deductions_60']
        policy = self._weekly_off_policy()
        people, created, number = [], 0, 0
        for row in rows:
            seats = builders.ensure_seats(builders.unit_at(root, row[1]), branch, row, SCOPE_BY_PRESET.get(row[2], 'default'))
            for seat in seats[:row[3]]:
                number += 1
                code = f"SB-{branch_spec['project_prefix']}{number:03d}"
                user, was_created = builders.ensure_person(
                    code, names.pick(branch_spec['names'], number + len(branch_spec['project_prefix']) * 7),
                    branch, seat, row[5], self.password, structure, policy)
                created += was_created
                people.append((user, row))
        return people, created

    @staticmethod
    def _weekly_off_policy():
        return WeeklyDayPolicy.objects.get_or_create(policy_code='WD-SUN', defaults=dict(
            name='Sunday Off', description='Monday to Saturday working, Sunday off.', saturday='working', sunday='off'))[0]

"""
Management command: setup_saibalaji

For the LIVE Sai Balaji installation. Creates the organisation structure from seed_data/saibalaji_production.json:
regions, branches, org units with their vacant seats (role preset and data scope), projects, leave rules (probation 200
days, PDF extra-CL slabs), the active leave types and the approval rules. It creates NO people, salaries, project managers
or site workers: HR adds those afterwards (bulk employee import or the hire wizard).

Safe to run again: it only adds what is missing and re-applies the rules. Everything runs in one transaction.

Run:  python manage.py setup_saibalaji --dry-run      # show what would be created, change nothing
      python manage.py setup_saibalaji                # build it
      python manage.py setup_saibalaji --file /path/to/structure.json
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts import services_saibalaji_setup as setup


class _DryRun(Exception):
    """Raised inside the transaction to roll a dry run back after it has computed its report."""


class Command(BaseCommand):
    help = 'Create the Sai Balaji organisation structure, projects and rules (no people). Safe to run again.'

    def add_arguments(self, parser):
        parser.add_argument('--file', default=str(setup.DATA_FILE), help='Structure file (default: the one in the repo).')
        parser.add_argument('--dry-run', action='store_true', help='Show what would be created, then roll everything back.')

    def handle(self, *args, **options):
        try:
            data = setup.load(options['file'])
        except (OSError, ValueError) as exc:
            raise CommandError(f'Cannot read the structure file: {exc}') from exc

        try:
            with transaction.atomic():
                report = setup.run(data)
                if options['dry_run']:
                    raise _DryRun()
        except _DryRun:
            self.stdout.write(self.style.WARNING('Dry run: nothing was saved. It would do this:'))
        except setup.SetupError as exc:
            raise CommandError(str(exc)) from exc
        else:
            self.stdout.write(self.style.SUCCESS('Sai Balaji structure is in place:'))
        for line in report.lines():
            self.stdout.write(f'  - {line}')

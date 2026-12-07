"""
Management command: run_review_automation

Runs the daily Review Case rules now (normally the scheduler runs them at 07:30): opens a probation review for everyone whose
probation ends within the next 7 days and has no open review yet, and alerts Admin. Safe to run again.

Run:  python manage.py run_review_automation
"""
from django.core.management.base import BaseCommand

from apps.performance.services_case_probation import run_probation_rule


class Command(BaseCommand):
    help = 'Open probation reviews due soon, alert Admin, and send review reminders (safe to re-run).'

    def handle(self, *args, **options):
        from apps.performance.services_case_reminders import run_reminders
        result = run_probation_rule()
        reminders = run_reminders()
        self.stdout.write(self.style.SUCCESS(f"Opened {len(result['opened'])} probation review(s): {', '.join(result['opened']) or '-'}; "
                                             f"skipped {result['skipped']}; reminders {reminders}."))

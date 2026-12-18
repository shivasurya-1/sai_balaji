"""
Sai Balaji payroll setup for a server: the client's payroll rules, with NO people and NO payroll runs.

    python manage.py setup_saibalaji_payroll --dry-run   # shows what it would change, saves nothing
    python manage.py setup_saibalaji_payroll             # applies it (safe to run again)

What it sets (decisions of 17 Dec 2026, the same values the local demo uses):
- Payroll Run Settings: attendance checked by HR only (no manager approval), back-to-back pay periods (lead 11 days:
  December pay = 20 Nov - 20 Dec), one day's pay = calendar days, PF/ESI/PT on earned pay, rupee rounding, income tax
  entered by hand, payslips only on request, performance hold 10%, PF 12% with the 25,000 ceiling, reimbursements off.
- The three salary structures from the salary sheet (Monthly CTC = Gross + employer PF + employer ESI):
  Head Office, Non-Technical, and No PF / ESI.
- Every active branch without a payroll config gets PF 12% / 12% on Basic with the 25,000 ceiling (an existing config is
  left exactly as HR set it).
- Telangana professional tax slabs, only if none are set yet.
"""
from __future__ import annotations

from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.payroll.models import BranchPayrollConfig, PayrollSettings, StatutoryConfig

PF_CEILING = Decimal('25000')

SETTINGS = {
    'approval_levels': PayrollSettings.APPROVAL_HR,
    'pay_day_basis': PayrollSettings.DAY_BASIS_CALENDAR,
    'period_lead_days': 11,
    'statutory_on_earned_pay': True,
    'deduct_income_tax': False,
    'contribution_rounding': PayrollSettings.ROUNDING_NEAREST,
    'net_pay_rounding': PayrollSettings.ROUNDING_NEAREST,
    'payslip_access': PayrollSettings.PAYSLIP_ACCESS_ON_REQUEST,
    'performance_hold_percent': Decimal('10'),
    'pf_default_rate': Decimal('12'),
    'pf_default_wage_ceiling': PF_CEILING,
    'enable_reimbursements': False,
    'enable_bonuses': True,
}


class Command(BaseCommand):
    help = 'Apply the Sai Balaji payroll rules (settings, salary structures, branch PF, Telangana PT). Creates no people.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Show what would change; save nothing.')

    def handle(self, *args, **options):
        dry = options['dry_run']
        with transaction.atomic():
            self._settings()
            self._structures()
            self._branches()
            self._pt()
            if dry:
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING('Dry run: nothing was saved.'))
                return
        self.stdout.write(self.style.SUCCESS('Sai Balaji payroll setup is in place.'))

    def _settings(self):
        row = PayrollSettings.objects.first() or PayrollSettings.objects.create()
        changed = [field for field, value in SETTINGS.items() if getattr(row, field) != value]
        for field in changed:
            setattr(row, field, SETTINGS[field])
        if changed:
            row.save(update_fields=[*changed, 'updated_at'])
        self.stdout.write(f'  - payroll settings: {", ".join(changed) if changed else "already as required"}')

    def _structures(self):
        # The same code the demo seed uses, so the server and the demo never drift.
        from apps.accounts.management.commands.seed_payroll_demo import Command as DemoSeed

        structures = DemoSeed()._structures()
        self.stdout.write(f'  - salary structures: {", ".join(s.name for s in structures.values())}')

    def _branches(self):
        from apps.branch.models import Branch

        created = []
        for branch in Branch.objects.filter(status='active'):
            _, was_created = BranchPayrollConfig.objects.get_or_create(branch=branch, defaults=dict(
                pf_applicable=True, pf_wage_ceiling=PF_CEILING, pf_employee_rate=Decimal('12'),
                pf_employer_rate=Decimal('12'), pf_wage_basis=BranchPayrollConfig.PF_WAGE_BASIC_ONLY))
            if was_created:
                created.append(branch.branch_name)
        self.stdout.write(f'  - branch PF config added for: {", ".join(created) if created else "none needed"}')

    def _pt(self):
        from apps.accounts import demo_saibalaji as sb
        from apps.branch.models import State

        state = State.objects.filter(name='Telangana').first()
        if state is None:
            self.stdout.write('  - Telangana not found: professional tax slabs skipped')
            return
        statutory, _ = StatutoryConfig.objects.get_or_create(state=state)
        if statutory.pt_slabs:
            self.stdout.write('  - Telangana PT slabs: already set')
            return
        StatutoryConfig.objects.filter(pk=statutory.pk).update(pt_applicable=True, pt_slabs=sb.TG_PT_SLABS)
        self.stdout.write('  - Telangana PT slabs: set')

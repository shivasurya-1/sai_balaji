"""
Management command: seed_saibalaji_demo

DEMO DATA ONLY: for a development database, never a live client installation. Loads a de-identified Sai Balaji roster
(made-up people carrying real designations, salaries, PF/ESI rules and day-by-day attendance codes) and builds the
whole company around it: region, the two companies as branches, salary structures, org chart with role presets,
project sites with their workers, holidays, a Sunday-off week, attendance and leave, then runs each company's payroll
cycle up to "payslips generated" so the figures can be reviewed (and compared with the roster's `expected` values).

The roster file is produced outside the repository (it is derived from client salary sheets) and passed with --roster.

Run:  python manage.py seed_saibalaji_demo --roster "D:/Sai balaji/saibalaji_demo_roster.json" --confirm-demo-server
      add --skip-payroll to stop after attendance
"""
import json
import secrets
from datetime import date, time, timedelta
from decimal import Decimal
from unittest import mock

from dateutil.relativedelta import relativedelta
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, transaction
from django.utils import timezone

from apps.accounts import demo_saibalaji as sb
from apps.accounts.demo_workforce_payroll import PayrollStepError, run_cycle
from apps.accounts.models import User
from apps.accounts.services_placement import assign_position
from apps.attendance.models import AttendanceRecord, WeeklyDayPolicy
from apps.attendance.services_hr import bulk_assign_weekly_off
from apps.branch.models import Region
from apps.hrms.models import APPROVAL_APPROVED, DURATION_FULL, DURATION_MORNING, REQ_APPROVED, Holiday, LeaveRequest
from apps.hrms.models_project import Project
from apps.hrms.services_project_sites import assign_to_project
from apps.payroll.models import EmployeeLoan, EmployeeSalaryConfig, PayrollAdjustment, PayrollSettings
from apps.payroll.services_loans import create_loan

# Excel attendance code -> (AttendanceRecord status, leave fraction, note)
CODE_STATUS = {
    'FD': ('present', 0, ''), 'P': ('present', 0, ''), 'HP': ('present', 0, 'Worked on a holiday'),
    'HD': ('half_day', 0, 'Half day'), 'HD/HDCL': ('on_leave', Decimal('0.5'), 'Half day + half casual leave'),
    'CL': ('on_leave', Decimal('1'), 'Casual leave'), 'L': ('on_leave', Decimal('1'), 'Casual leave'),
    'HL': ('on_leave', Decimal('0.5'), 'Half casual leave'), 'A': ('absent', 0, 'Absent'),
    'WO': ('weekly_off', 0, ''), 'H': ('holiday', 0, ''),
}


class Command(BaseCommand):
    help = 'Seed the Sai Balaji demo company from a de-identified roster file and run its payroll (dev databases only).'

    def add_arguments(self, parser):
        parser.add_argument('--roster', required=True, help='Path to the de-identified roster JSON (kept outside the repo).')
        parser.add_argument('--confirm-demo-server', action='store_true', help='Required: this writes demo people and payroll.')
        parser.add_argument('--skip-payroll', action='store_true')
        parser.add_argument('--actor-email', help='Superuser who runs payroll (default: the first superuser; one is created if none).')
        parser.add_argument('--password', help='Login password for people this run creates (default: a random one, printed once).')

    def handle(self, *args, **options):
        if not options['confirm_demo_server']:
            raise CommandError('Refusing to write without --confirm-demo-server.')
        with open(options['roster'], encoding='utf-8') as handle:
            roster = json.load(handle)['people']
        self.password = options['password'] or secrets.token_urlsafe(10)
        self.created_logins = 0
        actor = self.actor = self._actor(options['actor_email'])
        with mock.patch('apps.accounts.utils.send_template_email'), \
                mock.patch('apps.payroll.notifications._send_email'), mock.patch('apps.payroll.notifications._notify'):
            branches, structures, units = self._prepare(roster)
            people = self._people(roster, branches, structures, units)
            self._projects(people, branches, actor)
            self._attendance(people, actor)
            if not options['skip_payroll']:
                self._payroll(people, branches, actor)
        if self.created_logins:
            self.stdout.write(self.style.SUCCESS(f'Done. Login password for the {self.created_logins} account(s) created now: {self.password}'))
        else:
            self.stdout.write(self.style.SUCCESS('Done. No new accounts; existing ones keep the password from the run that created them.'))

    # ── setup ──────────────────────────────────────────────────────────────
    def _actor(self, email):
        query = User.objects.filter(is_active=True, is_superuser=True)
        actor = query.filter(email=email).first() if email else query.first()
        if actor is None:
            actor = User.objects.create_superuser(email='superadmin.sb@example.com', password=self.password, full_name='Super Admin',
                                                  employee_id='SB0000', date_of_joining=date(2020, 1, 1))
            self.created_logins += 1
            self.stdout.write('Created superuser superadmin.sb@example.com')
        return actor

    def _prepare(self, roster):
        region = Region.objects.get_or_create(code='TS', defaults=dict(name='Telangana'))[0]
        companies = sorted({p['company'] for p in roster})
        branches = {company: sb.ensure_company(company, region) for company in companies}
        for name, day, kind in sb.HOLIDAYS:
            Holiday.objects.get_or_create(name=name, date=day, branch=None, defaults=dict(holiday_type=kind, description=sb.HOLIDAY_TAG))
        self.policy = WeeklyDayPolicy.objects.get_or_create(policy_code='WD-SUN', defaults=dict(
            name='Sunday Off', description='Monday to Saturday working, Sunday off.', saturday='working', sunday='off'))[0]
        # The client's salary sheets: one day's pay = monthly pay / calendar days, PF/ESI/PT on earned pay, no TDS in payroll.
        settings_row = PayrollSettings.objects.first() or PayrollSettings.objects.create()
        settings_row.pay_day_basis = PayrollSettings.DAY_BASIS_CALENDAR
        settings_row.statutory_on_earned_pay = True
        settings_row.deduct_income_tax = False
        settings_row.performance_hold_percent = Decimal('10')
        settings_row.contribution_rounding = settings_row.net_pay_rounding = PayrollSettings.ROUNDING_NEAREST
        settings_row.save(update_fields=['pay_day_basis', 'statutory_on_earned_pay', 'deduct_income_tax', 'performance_hold_percent',
                                         'contribution_rounding', 'net_pay_rounding', 'updated_at'])
        return branches, sb.ensure_structures(), sb.ensure_org(companies)

    # ── people, org chart, salary ─────────────────────────────────────────
    def _people(self, roster, branches, structures, units):
        ordered = sorted(roster, key=lambda p: (p['company'], sb.department_for(p['designation']), -sb.seniority(p['designation']), p['code']))
        heads, people, created = {}, [], 0
        for person in ordered:
            close_old_connections()
            key = (person['company'], sb.department_for(person['designation']))
            user, was_created = self._person(person, branches[person['company']], units[key], structures, heads.get(key))
            created += was_created
            heads.setdefault(key, user)
            people.append((user, person))
            self._adjustments(user, person)
        self.created_logins += created
        self.stdout.write(f'Employees created: {created} of {len(roster)}')
        return people

    @transaction.atomic
    def _person(self, person, branch, unit, structures, head):
        email = f"{person['first_name']}.{person['last_name']}.{person['code']}{sb.EMAIL_SUFFIX}".lower()
        structure = structures[person.get('structure') or person['statement']]
        user = User.objects.filter(email=email).first()
        if user is not None:
            # Keep a rerun in step with the roster's salary split and performance-hold flag.
            EmployeeSalaryConfig.objects.filter(employee=user, is_active=True).update(
                salary_structure=structure, performance_hold=bool(person.get('performance_hold')))
            return user, False
        joined = date.fromisoformat(person['doj'])
        user = User.objects.create_user(
            email=email, password=self.password, full_name=f"{person['first_name']} {person['last_name']}",
            employee_id=person['code'], date_of_joining=joined, branch=branch.branch_name, branch_fk_id=branch.pk,
            employee_type='Consultant' if person['statement'] == 'without_deductions' else 'Permanent',
            work_location=branch.address, must_change_password=False,
            onboarding_status=User.ONBOARDING_COMPLETE, assessment_status=User.ASSESSMENT_COMPLETE,
            account_activated_at=timezone.now(),  # payroll and attendance only count activated accounts
        )
        seat = sb.new_seat(unit, branch, person['designation'], manages_team=head is None)
        assign_position(user, seat, effective_from=joined)
        if head is not None:
            User.objects.filter(pk=user.pk).update(reporting_manager=head)
        monthly, pf_mode, esi_mode = sb.salary_settings(person)
        EmployeeSalaryConfig.objects.create(
            employee=user, annual_ctc=monthly * 12, salary_structure=structure,
            effective_from=min(joined, date(2026, 4, 1)), reason=EmployeeSalaryConfig.REASON_INITIAL,
            pf_mode=pf_mode, esi_mode=esi_mode, performance_hold=bool(person.get('performance_hold')),
        )
        bulk_assign_weekly_off([user.employee_id], self.policy, joined)
        user.refresh_from_db()
        return user, True

    # One-off items from the salary sheet for this month: arrears and the manually entered income tax. Safe to rerun:
    # each (employee, month, label) is written once. The performance hold is a salary flag; advances become loans below.
    ADJUSTMENTS = (('arrears', PayrollAdjustment.ARREAR, 'Arrears'),
                   ('income_tax', PayrollAdjustment.DEDUCTION, 'Income tax (TDS)'))

    def _adjustments(self, user, person):
        start = sb.COMPANIES[person['company']][4][0]
        month = sb.COMPANIES[person['company']][4][1].replace(day=1)   # the month being paid (the period's end month)
        for key, kind, label in self.ADJUSTMENTS:
            if person.get(key):
                PayrollAdjustment.objects.get_or_create(employee=user, month=month, label=label,
                                                        defaults=dict(type=kind, amount=Decimal(str(person[key]))))
        # Earlier runs recorded the advance and the hold as one-off deductions; they are a loan and a salary flag now.
        PayrollAdjustment.objects.filter(employee=user, month=month, label__in=('Salary advance recovery', 'Performance pay held')).delete()
        installment = Decimal(str(person.get('advance_installment') or 0))
        if installment and not EmployeeLoan.objects.filter(employee=user).exists():
            # Given a month before this pay period (less a day), so exactly one instalment falls due inside it.
            # The sheet's "advance paid" can exceed 60 instalments; the demo keeps within the salary-advance limit.
            principal = min(max(installment, Decimal(str(person.get('advance_paid') or 0))), installment * 60)
            create_loan(employee=user, principal=principal,
                        monthly_installment=installment, disbursement_date=start - relativedelta(months=1) + timedelta(days=1),
                        approved_by=self.actor, notes='Demo seed')

    # ── project sites ──────────────────────────────────────────────────────
    def _projects(self, people, branches, actor):
        names = sb.site_names([p for _u, p in people])
        # Every running site needs a Project Manager (leave L1 goes to them). A site with no in-charge in the roster gets one of
        # its company's Project Managers in turn: one PM may run several sites.
        company_pms = {company: [u for u, p in people if p['company'] == company and sb.preset_for(p['designation']) == 'Project Manager']
                       for company in sb.COMPANIES}
        borrowed = 0
        for index, (label, name) in enumerate(names.items(), start=1):
            close_old_connections()
            workers = [(u, p) for u, p in people if p['site'].strip().upper() == label]
            company = workers[0][1]['company']
            start = sb.COMPANIES[company][4][0]
            manager = next((u for u, p in workers if sb.preset_for(p['designation']) == 'Project Manager'), None)
            if manager is None and company_pms[company]:
                manager = company_pms[company][borrowed % len(company_pms[company])]
                borrowed += 1
            project, _ = Project.objects.get_or_create(code=f'SITE-{index:02d}', defaults=dict(
                name=name, branch=branches[company], start_date=date(2025, 4, 1), project_manager=manager,
                site_address=f'{name}, Hyderabad', created_by=actor))
            for user, person in workers:
                assign_to_project([user], project, max(start, date.fromisoformat(person['doj'])), actor, reason='Demo seed')
                if manager is not None and user.pk != manager.pk:
                    User.objects.filter(pk=user.pk).update(reporting_manager=manager)
        self.stdout.write(f'Project sites: {len(names)}')

    # ── attendance and leave ───────────────────────────────────────────────
    def _attendance(self, people, actor):
        totals = {'records': 0, 'leave_requests': 0}
        for user, person in people:
            close_old_connections()
            joined = date.fromisoformat(person['doj'])
            done = set(AttendanceRecord.objects.filter(employee=user).values_list('date', flat=True))
            records, leaves = [], []
            for day_text, code in sorted(person['attendance'].items()):
                day = date.fromisoformat(day_text)
                if day < joined or day in done or code not in CODE_STATUS:
                    continue
                status, leave_days, note = CODE_STATUS[code]
                extra = {}
                if status in ('present', 'half_day'):
                    extra = dict(first_punch_in=time(9, 30), last_punch_out=time(18, 30) if status == 'present' else time(13, 30),
                                 total_working_minutes=480 if status == 'present' else 240)
                records.append(AttendanceRecord(employee=user, date=day, status=status, note=note, **extra))
                if leave_days:
                    leaves.append(LeaveRequest(
                        employee=user, leave_type='casual', duration=DURATION_FULL if leave_days == 1 else DURATION_MORNING,
                        start_date=day, end_date=day, total_days=leave_days, reason='Personal work', status=REQ_APPROVED,
                        l1_approver=user.reporting_manager, l1_status=APPROVAL_APPROVED, l2_approver=actor, l2_status=APPROVAL_APPROVED,
                    ))
            with transaction.atomic():
                AttendanceRecord.objects.bulk_create(records, ignore_conflicts=True)
                LeaveRequest.objects.bulk_create(leaves)
            totals['records'] += len(records)
            totals['leave_requests'] += len(leaves)
        self.stdout.write(f'Attendance written: {totals}')

    # ── payroll ────────────────────────────────────────────────────────────
    def _payroll(self, people, branches, actor):
        for company, branch in branches.items():
            close_old_connections()
            codes = [u.employee_id for u, p in people if p['company'] == company]
            try:
                outcome = run_cycle(actor, branch, sb.COMPANIES[company][4], codes, can_act_as_any_manager=True,
                                    tag=sb.CYCLE_TAG, stop_before_paid=True)
                self.stdout.write('Payroll ' + outcome)
            except PayrollStepError as exc:
                self.stdout.write(self.style.WARNING(f'Payroll {company} stopped: {exc}'))

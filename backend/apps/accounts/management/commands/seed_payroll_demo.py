"""
Management command: seed_payroll_demo

DEMO DATA ONLY: for a development database, never a live client installation. Creates 18 made-up EMPLOYEES (no
workers) on the client's salary-sheet structures (owner's rules, 17 Dec 2026), writes their attendance for one employee
pay period, runs payroll to "payslips generated", and prints each payslip next to the same figures worked out
independently from the sheet's formulas, so the demo can show the app matches the client's Excel.

    CTC = Gross + employer PF + employer ESI;  Head Office Gross = ROUND(CTC / 1.1045) with ESI, / 1.072 without, CTC - 3,000
    capped;  Non-Technical 1.1345 / 1.102;  components ROUND(Gross x %);  earned = ROUND(fixed x paid / days) each
    PF = ROUND(MIN(earned Basic, 25,000) x 12%) (employee on full earned Basic with VPF);  ESI = ROUNDUP(earned Gross x %)
    PT on earned Gross;  income tax entered by hand;  loan recovery as entered for the month (no fixed EMI)

Run:  python manage.py seed_payroll_demo --confirm-demo-server [--pay-month 2026-12] [--password ...]
"""
import secrets
from datetime import date, time, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from unittest import mock

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts import demo_payroll_employees as roster
from apps.accounts import demo_saibalaji as sb
from apps.accounts.demo_workforce_payroll import PayrollStepError, run_cycle
from apps.accounts.models import EmployeeProfile, OrgUnit, User
from apps.accounts.services_employee_id import issue_employee_id
from apps.accounts.services_placement import assign_position
from apps.attendance.models import AttendanceRecord
from apps.branch.models import Branch, City, Region, State
from apps.payroll.models import (
    BranchPayrollConfig, EmployeeLoan, EmployeePayslip, EmployeeSalaryConfig, PayrollAdjustment, PayrollCycle, PayrollSettings,
    SalaryComponent, SalaryStructure, StatutoryConfig,
)
from apps.payroll.services_loan_flexible import set_cycle_recovery
from apps.payroll.services_loans import create_loan
from apps.payroll.services_pay_periods import EMPLOYEE_PERIOD_LEAD_DAYS, employee_pay_period

JOINED = date(2026, 4, 1)
PF_CEILING = Decimal('25000')
ONE = Decimal('1')


def _rupee(amount) -> Decimal:
    """Excel ROUND(x, 0)."""
    return Decimal(amount).quantize(ONE, ROUND_HALF_UP)


def _roundup(amount) -> Decimal:
    """Excel ROUNDUP(x, 0) for positive amounts."""
    return Decimal(amount).quantize(ONE, ROUND_CEILING)


def expected_payslip(ctc: int, category: str, days: int, lop: Decimal, tds: int, vpf: bool, loan: int = 0) -> dict:
    """The salary sheet's formulas written out on their own (not through the payroll engine)."""
    ctc = Decimal(ctc)
    components = [pct for _name, _kind, pct in roster.STRUCTURES[category][2]]
    share = Decimal(roster.BASIC_SHARE[category]) / 100
    has_pf = category != 'none'
    fixed_gross = ctc
    if has_pf:
        with_esi = _rupee(ctc / (1 + Decimal('0.12') * share + Decimal('0.0325')))
        fixed_gross = with_esi if with_esi <= 21000 else _rupee(ctc / (1 + Decimal('0.12') * share))
        if fixed_gross * share > PF_CEILING:
            fixed_gross = ctc - PF_CEILING * Decimal('0.12')
    fixed = [_rupee(fixed_gross * pct / 100) for pct in components]
    paid = (Decimal(days) - lop) / Decimal(days)
    earned = [_rupee(amount * paid) for amount in fixed]
    earned_gross, earned_basic = sum(earned), earned[0]
    eps_wage = min(earned_basic, PF_CEILING)
    employer_pf = _rupee(eps_wage * Decimal('0.12')) if has_pf else Decimal(0)
    employee_pf = (_rupee((earned_basic if vpf else eps_wage) * Decimal('0.12'))) if has_pf else Decimal(0)
    has_esi = has_pf and fixed_gross <= 21000
    esi_employer = _roundup(earned_gross * Decimal('0.0325')) if has_esi else Decimal(0)
    esi_employee = _roundup(earned_gross * Decimal('0.0075')) if has_esi else Decimal(0)
    pt = Decimal(0 if earned_gross <= 15000 else 150 if earned_gross <= 20000 else 200)
    net = earned_gross - employee_pf - esi_employee - pt - tds - loan
    return dict(gross=sum(fixed), earned=earned_gross, employer_pf=employer_pf, employee_pf=employee_pf,
                esi_employee=esi_employee, esi_employer=esi_employer, pt=pt, net=net)


class Command(BaseCommand):
    help = 'Seed 18 demo employees on the salary-sheet structures and run one pay period (dev databases only).'

    def add_arguments(self, parser):
        parser.add_argument('--confirm-demo-server', action='store_true', help='Required: this writes demo people and payroll.')
        parser.add_argument('--pay-month', default='2026-12', help='Salary month YYYY-MM (default 2026-12: 20 Nov - 20 Dec; periods run back to back).')
        parser.add_argument('--stop-at-approval', action='store_true',
                            help="Leave the demo run waiting at the Approval step, so Admin/HR can review, change and submit attendance.")
        parser.add_argument('--password', help='Login password for accounts this run creates (default: random, printed once).')

    def handle(self, *args, **options):
        if not options['confirm_demo_server']:
            raise CommandError('Refusing to write without --confirm-demo-server.')
        year, month = (int(part) for part in options['pay_month'].split('-'))
        self.password = options['password'] or secrets.token_urlsafe(10)
        actor = User.objects.filter(is_active=True, is_superuser=True).first()
        if actor is None:
            raise CommandError('No active superuser: create one first (python manage.py createsuperuser).')
        with mock.patch('apps.accounts.utils.send_template_email'), \
                mock.patch('apps.payroll.notifications._send_email'), mock.patch('apps.payroll.notifications._notify'):
            branch = self._branch()
            structures = self._structures()
            self._settings()
            start, end = employee_pay_period(year, month, PayrollSettings.objects.first().period_lead_days)
            people, created = self._people(branch, structures, end.replace(day=1))
            loans = self._loans(people, actor, start)
            self._attendance(people, start, end)
            pay_date = date(year, month, 1) + timedelta(days=31)
            pay_date = pay_date.replace(day=1) - timedelta(days=1)       # last day of the salary month
            try:
                outcome = run_cycle(actor, branch, (start, end, pay_date), [u.employee_id for u, _ in people],
                                    can_act_as_any_manager=True, tag=roster.CYCLE_TAG, stop_before_paid=True,
                                    stop_at_attendance=options['stop_at_approval'])
                self.stdout.write('Payroll ' + outcome)
            except PayrollStepError as exc:
                raise CommandError(f'Payroll stopped: {exc}') from exc
            recovered = None if options['stop_at_approval'] else self._recoveries(branch, start, end, loans)
        if options['stop_at_approval']:
            self.stdout.write(self.style.SUCCESS(
                'The demo run is waiting at the Approval step: open Payroll, review and change attendance, then '
                'Submit attendance and continue the run (enter loan recoveries in Earnings & Deductions).'))
        else:
            self._compare(people, start, end, recovered)
        if created:
            self.stdout.write(self.style.SUCCESS(f'{created} account(s) created; login password: {self.password}'))

    # ── setup ──────────────────────────────────────────────────────────────
    def _branch(self) -> Branch:
        state = State.objects.get(name='Telangana')
        region = Region.objects.get_or_create(code='TS', defaults=dict(name='Telangana'))[0]
        city = City.objects.get_or_create(name='Hyderabad', state=state)[0]
        branch, _ = Branch.objects.get_or_create(branch_code=roster.BRANCH_CODE, defaults=dict(
            branch_name=roster.BRANCH_NAME, address='Demo office, Hyderabad', state=state, city=city, region=region))
        BranchPayrollConfig.objects.update_or_create(branch=branch, defaults=dict(
            pf_applicable=True, pf_wage_ceiling=PF_CEILING, pf_employee_rate=Decimal('12'), pf_employer_rate=Decimal('12'),
            pf_wage_basis=BranchPayrollConfig.PF_WAGE_BASIC_ONLY))
        statutory, _ = StatutoryConfig.objects.get_or_create(state=state)
        if not statutory.pt_slabs:
            StatutoryConfig.objects.filter(pk=statutory.pk).update(pt_applicable=True, pt_slabs=sb.TG_PT_SLABS)
        return branch

    def _structures(self) -> dict:
        """The sheet's structures, kept in step with the roster's split on every run."""
        out = {}
        for key, (name, old_name, components, esi_in_ctc) in roster.STRUCTURES.items():
            if old_name and not SalaryStructure.objects.filter(name=name).exists():
                SalaryStructure.objects.filter(name=old_name).update(name=name)
            structure, _ = SalaryStructure.objects.update_or_create(name=name, defaults=dict(
                is_active=True, ctc_includes_employer_pf=True, employer_esi_in_ctc=esi_in_ctc,
                description=('Monthly CTC = Gross + employer PF + employer ESI.' if esi_in_ctc else
                             'No PF / ESI: employer PF and ESI are nil, so Gross = Monthly CTC.') + ' Split: '
                            + ', '.join(f'{component} {percent}%' for component, _kind, percent in components) + ' of Gross.'))
            current = [(c.name, c.component_type, int(c.value)) for c in structure.components.order_by('order')]
            if current != [(component, kind, percent) for component, kind, percent in components]:
                structure.components.all().delete()
                for order, (component, kind, percent) in enumerate(components):
                    SalaryComponent.objects.create(structure=structure, name=component, component_type=kind,
                                                   calculation_type=SalaryComponent.CALC_PCT_CTC, value=percent, order=order)
            out[key] = structure
        return out

    def _settings(self):
        row = PayrollSettings.objects.first() or PayrollSettings.objects.create()
        row.pay_day_basis = PayrollSettings.DAY_BASIS_CALENDAR
        row.statutory_on_earned_pay = True
        row.deduct_income_tax = False                    # income tax is entered by hand (adjustment)
        row.period_lead_days = row.period_lead_days or EMPLOYEE_PERIOD_LEAD_DAYS   # back-to-back periods
        row.contribution_rounding = row.net_pay_rounding = PayrollSettings.ROUNDING_NEAREST
        row.save(update_fields=['pay_day_basis', 'statutory_on_earned_pay', 'deduct_income_tax', 'period_lead_days',
                                'contribution_rounding', 'net_pay_rounding', 'updated_at'])

    # ── people ─────────────────────────────────────────────────────────────
    def _people(self, branch, structures, month):
        root = OrgUnit.objects.get_or_create(name=roster.BRANCH_NAME, parent=None)[0]
        people, created = [], 0
        for number, row in enumerate(roster.EMPLOYEES, start=1):
            department = sb.department_for(row[2].upper())
            unit = OrgUnit.objects.get_or_create(name=department, parent=root, defaults=dict(is_department_level=True))[0]
            user, was_created = self._person(row, branch, unit, structures)
            created += was_created
            self._complete_profile(user, number, department)
            people.append((user, row))
            tds = row[7]
            if tds:
                # One-off items belong to the month being paid (the month the period ends in). Earlier runs filed them
                # under the month the period started in: move those.
                PayrollAdjustment.objects.filter(employee=user, label='Income tax (TDS)').exclude(month=month).delete()
                PayrollAdjustment.objects.update_or_create(
                    employee=user, month=month, label='Income tax (TDS)',
                    defaults=dict(type=PayrollAdjustment.DEDUCTION, amount=Decimal(tds)))
        self.stdout.write(f'Employees: {len(people)} ({created} new)')
        return people, created

    @transaction.atomic
    def _person(self, row, branch, unit, structures):
        first, last, designation, ctc, category, *_rest, vpf = row
        email = f'{first}.{last}{roster.EMAIL_SUFFIX}'.lower()
        has_pf = category != 'none'
        salary = dict(
            annual_ctc=Decimal(ctc) * 12, salary_structure=structures[category],
            pf_mode=(EmployeeSalaryConfig.PF_MODE_EMPLOYEE_ACTUAL if vpf else EmployeeSalaryConfig.PF_MODE_CAPPED)
            if has_pf else EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE,
            esi_mode=EmployeeSalaryConfig.ESI_MODE_STATE if has_pf else EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE,
        )
        user = User.objects.filter(email=email).first()
        if user is not None:
            EmployeeSalaryConfig.objects.filter(employee=user, is_active=True).update(**salary)   # keep in step with the roster
            return user, False
        user = User.objects.create_user(
            email=email, password=self.password, full_name=f'{first} {last}',
            employee_id=issue_employee_id('Permanent', JOINED), date_of_joining=JOINED,
            branch=branch.branch_name, branch_fk_id=branch.pk, employee_type='Permanent', work_location=branch.address,
            must_change_password=False, onboarding_status=User.ONBOARDING_COMPLETE,
            assessment_status=User.ASSESSMENT_COMPLETE, account_activated_at=timezone.now(),
        )
        assign_position(user, sb.new_seat(unit, branch, designation.upper(), manages_team=False), effective_from=JOINED)
        EmployeeSalaryConfig.objects.create(employee=user, effective_from=JOINED, reason=EmployeeSalaryConfig.REASON_INITIAL, **salary)
        user.refresh_from_db()
        return user, True

    @staticmethod
    def _complete_profile(user, number, department):
        """Department, and obviously fake bank details (Demo Bank, IFSC DEMO0000001) so the bank-transfer step has data."""
        User.objects.filter(pk=user.pk).update(department=department)
        EmployeeProfile.objects.update_or_create(user=user, defaults=dict(
            account_number=f'99990000{number:04d}', ifsc_code='DEMO0000001', bank_name='Demo Bank',
            bank_branch_name='Demo branch', account_holder_name=user.full_name, account_type=EmployeeProfile.ACCOUNT_SAVINGS))

    def _attendance(self, people, start, end):
        days = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
        work_days = [day for day in days if day.weekday() != 6]
        for user, row in people:
            absent, half = row[5], row[6]
            # Absences spread through the period, then half days on the next working days.
            step = max(1, len(work_days) // max(1, absent + half))
            picked = work_days[1::step][:absent + half]
            status_for = {day: 'absent' for day in picked[:absent]} | {day: 'half_day' for day in picked[absent:]}
            records = []
            for day in days:
                status = 'weekly_off' if day.weekday() == 6 else status_for.get(day, 'present')
                extra = {}
                if status in ('present', 'half_day'):
                    extra = dict(first_punch_in=time(9, 30), last_punch_out=time(18, 30) if status == 'present' else time(13, 30),
                                 total_working_minutes=480 if status == 'present' else 240)
                records.append(AttendanceRecord(employee=user, date=day, status=status, **extra))
            AttendanceRecord.objects.filter(employee=user, date__range=(start, end)).delete()
            AttendanceRecord.objects.bulk_create(records)

    # ── loans (no fixed EMI: recovery entered on the run) ──────────────────
    def _loans(self, people, actor, start) -> dict:
        """One flexible loan for each roster person in LOANS, recorded once (re-runs find it by its note)."""
        loans = {}
        for user, row in people:
            terms = roster.LOANS.get((row[0], row[1]))
            if terms is None:
                continue
            loan = EmployeeLoan.objects.filter(employee=user, notes=roster.LOAN_NOTE, repayment_mode=EmployeeLoan.MODE_FLEXIBLE).first()
            if loan is None:
                loan = create_loan(employee=user, principal=Decimal(terms[0]), disbursement_date=start - timedelta(days=10),
                                   approved_by=actor, notes=roster.LOAN_NOTE)
            loans[user.pk] = (loan, Decimal(terms[1]))
        self.stdout.write(f'Flexible loans: {len(loans)}')
        return loans

    def _recoveries(self, branch, start, end, loans) -> dict:
        """Enter this month's recovery on the computed payroll, as Admin does in Earnings & deductions."""
        cycle = (PayrollCycle.objects.filter(branch=branch, cycle_start=start, cycle_end=end)
                 .exclude(status=PayrollCycle.STATUS_CANCELLED).order_by('-created_at').first())
        if cycle is None or cycle.status != PayrollCycle.STATUS_PAYSLIPS_GENERATED:
            self.stdout.write(self.style.WARNING('Loan recoveries not entered: the payroll is not at "payslips generated".'))
            return {}
        for loan, amount in loans.values():
            set_cycle_recovery(loan, cycle, amount)
        return {employee_id: amount for employee_id, (_loan, amount) in loans.items()}

    # ── check ──────────────────────────────────────────────────────────────
    def _compare(self, people, start, end, recovered):
        days = (end - start).days + 1
        header = (f"{'Employee':<17}{'CTC':>7}{'Gross':>7}{'LOP':>5}{'Earned':>8}{'ErPF':>6}{'ErESI':>6}{'EePF':>6}{'EeESI':>6}"
                  f"{'PT':>5}{'TDS':>6}{'Loan':>6}{'Net':>7}  check")
        self.stdout.write(f'\nPay period {start} to {end} ({days} days)\n{header}')
        mismatches = 0
        for user, row in people:
            payslip = EmployeePayslip.objects.filter(employee=user, cycle__cycle_start=start, cycle__cycle_end=end).first()
            if payslip is None:
                self.stdout.write(f'{user.full_name:<17} no payslip')
                mismatches += 1
                continue
            lop = Decimal(payslip.lop_days)
            loan = recovered.get(user.pk, Decimal(0))
            want = expected_payslip(row[3], row[4], days, lop, row[7], row[8], loan)
            got = dict(gross=payslip.gross_earnings, earned=payslip.gross_earnings - payslip.lop_deduction,
                       employer_pf=payslip.pf_employer, esi_employer=payslip.esi_employer, employee_pf=payslip.pf_employee,
                       esi_employee=payslip.esi_employee, pt=payslip.pt_deduction, net=payslip.net_pay)
            wrong = [key for key, value in got.items() if Decimal(value) != want[key]]
            mismatches += bool(wrong)
            self.stdout.write(
                f'{user.full_name:<17}{row[3]:>7}{got["gross"]:>7.0f}{lop:>5}{got["earned"]:>8.0f}{got["employer_pf"]:>6.0f}'
                f'{got["esi_employer"]:>6.0f}{got["employee_pf"]:>6.0f}{got["esi_employee"]:>6.0f}{got["pt"]:>5.0f}{row[7]:>6}{loan:>6.0f}'
                f'{got["net"]:>7.0f}  {"ok" if not wrong else "DIFFERS: " + ", ".join(wrong)}')
        style = self.style.SUCCESS if not mismatches else self.style.WARNING
        self.stdout.write(style(f'{len(people) - mismatches} of {len(people)} payslips match the salary sheet exactly.'))

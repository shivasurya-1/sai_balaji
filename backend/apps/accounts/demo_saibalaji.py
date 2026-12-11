"""
Builders for the `seed_saibalaji_demo` command: a Sai Balaji demo company built from a de-identified roster file.

The roster (JSON, kept OUTSIDE the repository) holds made-up people carrying the client's real designation, salary,
PF/ESI rules, arrears, salary advance and day-by-day attendance codes. Nothing here contains client data: site names are
invented, every email is @example.com and employee codes are SB0001... This module only creates structure.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from apps.accounts.models import OrgUnit, PermissionTemplate, Position
from apps.branch.models import Branch, City, Region, State
from apps.payroll.models import BranchPayrollConfig, EmployeeSalaryConfig, SalaryComponent, SalaryStructure, StatutoryConfig

EMAIL_SUFFIX = '.sb@example.com'
CYCLE_TAG = 'SAIBALAJI-DEMO'
HOLIDAY_TAG = 'Sai Balaji demo seed'

# (code, name, address, is_headquarter, payroll period (start, end, pay date)) per company in the roster.
COMPANIES = {
    'TG': ('SSBE-HO', 'SSBE Head Office', 'Head Office, Hyderabad', True, (date(2026, 9, 20), date(2026, 10, 20), date(2026, 10, 31))),
    'MEP': ('MEP-HYD', 'MEP LLP Hyderabad', 'MEP LLP office, Hyderabad', False, (date(2026, 10, 21), date(2026, 11, 20), date(2026, 11, 30))),
}
HOLIDAYS = [
    ('Gandhi Jayanti', date(2026, 10, 2), 'national'),
    ('Bathukamma', date(2026, 10, 19), 'regional'),
    ('Vijayadashami', date(2026, 10, 20), 'regional'),
    ('Deepavali', date(2026, 11, 9), 'regional'),
]
# Telangana PT, continuous so a gross with paise between two slabs still matches one.
TG_PT_SLABS = [
    {'min': 0, 'max': 15000, 'amount': 0},
    {'min': 15000.01, 'max': 20000, 'amount': 150},
    {'min': 20000.01, 'max': None, 'amount': 200},
]
PF_CEILING = Decimal('25000')

# Salary structure per statement type in the client's sheets: (name, [(component, type, % of monthly CTC)]).
STRUCTURES = {
    'with_deductions': ('SSBE Staff (PF & ESI)', [('Basic', 'earning', 85), ('HRA', 'allowance', 5), ('Allowances', 'allowance', 5), ('Other Allowances', 'allowance', 5)]),
    # Many staff rows in the sheet split gross 60/20/10/10 instead of 85/5/5/5; the roster says which one ('structure').
    'with_deductions_60': ('SSBE Staff 60% Basic (PF & ESI)', [('Basic', 'earning', 60), ('HRA', 'allowance', 20), ('Allowances', 'allowance', 10), ('Other Allowances', 'allowance', 10)]),
    'without_deductions': ('SSBE Consultants (no PF / ESI)', [('Basic', 'earning', 60), ('HRA', 'allowance', 20), ('Allowances', 'allowance', 10), ('Other Allowances', 'allowance', 10)]),
    'mep': ('MEP LLP Staff', [('Basic', 'earning', 60), ('HRA', 'allowance', 15), ('Other Allowance', 'allowance', 25)]),
}

# Invented site names (the client's real project names are never used).
SITE_NAMES = [
    'Lotus Heights', 'Green Valley Towers', 'Silver Oak Residency', 'Riverfront Plaza', 'Sunrise Business Park',
    'Maple Grove Villas', 'Skyline Commercial Hub', 'Palm Meadows', 'Crystal Square', 'Harbour View Apartments',
    'Cedar Point Tech Park', 'Emerald Gardens', 'Orchid Enclave', 'Banyan Court', 'Coral Bay Hotel',
    'Granite Ridge', 'Willow Creek Mall', 'Summit Heights', 'Lakeview Hospital', 'Meadow Brook School',
    'Pinecrest Towers', 'Ivory Square', 'Golden Gate Residency', 'Bluebell Park',
]
HEAD_OFFICE_SITES = {'HEAD OFFICE', 'HO', ''}

# Department by designation keyword, first match wins.
DEPARTMENTS = [
    (('ACCOUNT', 'AUDIT'), 'Accounts & Audit'),
    (('HR', 'RECEPTION', 'FRONT DESK', 'OFFICE ASST'), 'HR & Admin'),
    (('PURCHASE', 'PROCUREMENT', 'STORE'), 'Purchase & Stores'),
    (('QS', 'CAD', 'DESIGN', 'TENDER', 'COSTING', 'ESTIMATION'), 'QS, Design & Tenders'),
    (('PROJECT', 'APM', 'AVP', 'VP', 'CO-ORDINATOR', 'CONTRACTS'), 'Projects'),
    (('MARKETING', 'LIASION', 'LIAISON'), 'Business Development'),
]
DEFAULT_DEPARTMENT = 'Site Execution'


def department_for(designation: str) -> str:
    upper = designation.upper()
    for keywords, department in DEPARTMENTS:
        if any(keyword in upper for keyword in keywords):
            return department
    return DEFAULT_DEPARTMENT


def seniority(designation: str) -> int:
    upper = designation.upper()
    for score, keywords in ((5, ('VP', 'GENERAL MANAGER', 'HEAD')), (4, ('MANAGER',)), (3, ('SR', 'SENIOR')), (2, ('ENGINEER', 'EXECUTIVE', 'OFFICER'))):
        if any(keyword in upper for keyword in keywords):
            return score
    return 1


def preset_for(designation: str) -> str:
    """The role preset a seat gets, by designation."""
    upper = designation.upper()
    # The client treats a site Incharge as the project's manager (decision 2026-12-10).
    if upper in {'PROJECT MANAGER', 'APM', 'INCHARGE'}:
        return 'Project Manager'
    if 'SR HR' in upper or 'SENIOR HR' in upper:
        return 'Head Office HR'
    if any(word in upper for word in ('GENERAL MANAGER', 'AVP', 'VP ', 'VP CONTRACTS', 'PROCUREMENT HEAD')):
        return 'Management'
    return 'Employee'


def ensure_company(company: str, region: Region) -> Branch:
    code, name, address, is_hq, _period = COMPANIES[company]
    state = State.objects.get(name='Telangana')
    city = City.objects.get_or_create(name='Hyderabad', state=state)[0]
    branch, _ = Branch.objects.get_or_create(branch_code=code, defaults=dict(
        branch_name=name, address=address, state=state, city=city, is_headquarter=is_hq, region=region))
    BranchPayrollConfig.objects.get_or_create(branch=branch, defaults=dict(pf_applicable=True, pf_wage_ceiling=PF_CEILING))
    statutory, _ = StatutoryConfig.objects.get_or_create(state=state)
    if not statutory.pt_slabs:
        StatutoryConfig.objects.filter(pk=statutory.pk).update(pt_applicable=True, pt_slabs=TG_PT_SLABS)
    return branch


def ensure_structures() -> dict:
    out = {}
    for key, (name, components) in STRUCTURES.items():
        structure, created = SalaryStructure.objects.get_or_create(name=name, defaults=dict(is_active=True))
        if created:
            for order, (component, kind, percent) in enumerate(components):
                SalaryComponent.objects.create(structure=structure, name=component, component_type=kind,
                                               calculation_type=SalaryComponent.CALC_PCT_CTC, value=percent, order=order)
        out[key] = structure
    return out


def ensure_org(companies) -> dict:
    """Sai Balaji Group -> company -> department units. Returns {(company, department): unit}."""
    root = OrgUnit.objects.get_or_create(name='Sai Balaji Group', parent=None)[0]
    units = {}
    for company in companies:
        company_unit = OrgUnit.objects.get_or_create(name=COMPANIES[company][1], parent=root)[0]
        for department in [d for _k, d in DEPARTMENTS] + [DEFAULT_DEPARTMENT]:
            units[(company, department)] = OrgUnit.objects.get_or_create(
                name=department, parent=company_unit, defaults=dict(is_department_level=True))[0]
    return units


def new_seat(unit: OrgUnit, branch: Branch, designation: str, manages_team: bool) -> Position:
    seat = Position.objects.create(org_unit=unit, branch=branch, title=designation.title(), grade='L1', can_manage_team=manages_team)
    template = PermissionTemplate.objects.filter(name=preset_for(designation)).first()
    if template is not None:
        from apps.accounts.services_permission_templates import apply_template
        apply_template(template, [seat], None)
        if manages_team and not seat.can_manage_team:
            Position.objects.filter(pk=seat.pk).update(can_manage_team=True)
    return seat


def salary_settings(person: dict) -> tuple:
    """(monthly CTC, pf_mode, esi_mode) for one roster person, following their statement's rules."""
    statement = person['statement']
    if statement == 'without_deductions':
        return Decimal(str(person['fixed_ctc'] or person['ctc_2026'])), EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE, EmployeeSalaryConfig.ESI_MODE_NOT_APPLICABLE
    if statement == 'mep':
        pf = EmployeeSalaryConfig.PF_MODE_EMPLOYEE_ACTUAL if person.get('pf_applicable') else EmployeeSalaryConfig.PF_MODE_NOT_APPLICABLE
        return Decimal(str(person['gross'])), pf, EmployeeSalaryConfig.ESI_MODE_STATE
    pf = EmployeeSalaryConfig.PF_MODE_CAPPED if person['pf_capped'] else EmployeeSalaryConfig.PF_MODE_EMPLOYEE_ACTUAL
    return Decimal(str(person['gross'])), pf, EmployeeSalaryConfig.ESI_MODE_STATE


def site_names(roster: list) -> dict:
    """Real site label -> invented name, in a stable order."""
    real = sorted({p['site'].strip().upper() for p in roster if p['site'].strip().upper() not in HEAD_OFFICE_SITES})
    return {label: SITE_NAMES[index % len(SITE_NAMES)] + ('' if index < len(SITE_NAMES) else f' {index // len(SITE_NAMES) + 1}')
            for index, label in enumerate(real)}

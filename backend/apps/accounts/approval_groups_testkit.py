"""
Test fixture for the approval-group tests (not used at runtime): a small synthetic company shaped like the Sai Balaji
structure - Head Office with departments, a regional branch with two Regional Admins and a Branch HR, Power Controls with
its Director, a site with its Project Manager - and the client's initial approval groups built through the same setup code
the live installation uses. Everyone is @example.com.
"""
from __future__ import annotations

from datetime import date

from apps.accounts.factories import make_permission, make_user
from apps.accounts.models import OrgUnit, Placement, Position, PositionPermission, PermissionTemplate
from apps.accounts.services_saibalaji_approvals_setup import ensure_approval_groups
from apps.accounts.services_saibalaji_setup import SetupReport, load

APPROVE = ['leave.view', 'leave.approve', 'wfh.approve', 'attendance.view', 'attendance.create', 'employees.view']
ROLES = {
    'Head Office HR': ('company', False, APPROVE + ['payroll.view']),
    'Regional Admin': ('region', False, APPROVE),
    'Branch HR': ('branch', False, APPROVE),
    'Department Head': ('default', True, APPROVE),
    'Project Manager': ('default', True, APPROVE),
    'Executive Director': ('default', True, APPROVE),
    'Director': ('branch', True, APPROVE),
    'Employee': ('default', False, []),
}


class World:
    """Builds the company; every person is an attribute (self.ho_hr, self.ra1, ...)."""

    def __init__(self):
        from apps.branch.models import Branch, City, Region, State

        state = State.objects.first() or State.objects.create(name='Test State', code='TST')
        city = City.objects.create(state=state, name='Test City')
        region = Region.objects.get_or_create(code='TRG', defaults={'name': 'Test Region'})[0]

        def branch(code, name, hq=False):
            return Branch.objects.create(branch_code=code, branch_name=name, address='x', state=state, city=city,
                                         region=region, is_headquarter=hq)

        self.ho, self.blr, self.pwc = branch('SSBE-HO', 'Head Office', True), branch('BLR', 'Bengaluru'), branch('PWC', 'Power Controls')
        self.templates = {}
        for name, (scope, team, codes) in ROLES.items():
            template, _ = PermissionTemplate.objects.get_or_create(name=name)
            template.data_scope, template.can_manage_team = scope, team
            template.save()
            template.permissions.set([make_permission(code) for code in codes])
            self.templates[name] = template
        root = OrgUnit.objects.create(name='Sai Balaji Group')
        ho_unit = OrgUnit.objects.create(name='SSBE Head Office', parent=root)
        self.units = {
            'hr': OrgUnit.objects.create(name='HR & Admin', parent=ho_unit),
            'accounts': OrgUnit.objects.create(name='Accounts & Audit', parent=ho_unit, is_department_level=True),
            'management': OrgUnit.objects.create(name='Management', parent=ho_unit),
            'projects': OrgUnit.objects.create(name='Projects', parent=ho_unit),
            'pwc': OrgUnit.objects.create(name='Power Controls', parent=root),
            'blr': OrgUnit.objects.create(name='Bengaluru Branch', parent=root),
        }
        self._people()
        self._site()

    def person(self, key, unit, role, branch, *, chief=False, title=''):
        self._count = getattr(self, '_count', 0) + 1
        user = make_user(f'{key}@example.com', employee_id=f'AGT{self._count:03d}', full_name=key.replace('_', ' ').title(),
                         branch=branch.branch_name, branch_fk=branch)
        self.seat(user, unit, role, branch, chief=chief, title=title or key)
        setattr(self, key, user)
        return user

    def seat(self, user, unit, role, branch, *, chief=False, title=''):
        template = self.templates[role]
        position = Position.objects.create(
            org_unit=self.units[unit], title=title, branch=branch, is_chief=chief, permission_template=template,
            data_scope=template.data_scope, can_manage_team=template.can_manage_team,
        )
        for permission in template.permissions.all():
            PositionPermission.objects.create(position=position, permission=permission)
        Placement.objects.create(position=position, employee=user, effective_from=date(2000, 1, 1))
        return position

    def _people(self):
        p = self.person
        p('ho_hr', 'hr', 'Head Office HR', self.ho)
        p('ho_hr_two', 'hr', 'Head Office HR', self.ho)
        p('hr_exec', 'hr', 'Employee', self.ho)
        p('ed', 'management', 'Executive Director', self.ho, title='Executive Director')
        p('dept_head', 'accounts', 'Department Head', self.ho, chief=True)
        p('accountant', 'accounts', 'Employee', self.ho)
        p('ho_pm', 'projects', 'Project Manager', self.ho)
        p('director', 'pwc', 'Director', self.pwc, chief=True, title='Director')
        p('pwc_engineer', 'pwc', 'Employee', self.pwc)
        p('ra1', 'blr', 'Regional Admin', self.blr)
        p('ra2', 'blr', 'Regional Admin', self.blr)
        p('branch_hr', 'blr', 'Branch HR', self.blr)
        p('blr_clerk', 'blr', 'Employee', self.blr)
        p('blr_pm', 'blr', 'Project Manager', self.blr)

    def _site(self):
        from apps.hrms.models_project import Project, ProjectSiteAssignment

        self.site = Project.objects.create(code='TS-01', name='Test Site', branch=self.ho, start_date=date(2020, 1, 1),
                                           project_manager=self.ho_pm)
        self.remote_site = Project.objects.create(code='HYD-P04', name='Remote Site', branch=self.ho, start_date=date(2020, 1, 1))
        self.site_worker = self.person('site_worker', 'projects', 'Employee', self.ho)
        ProjectSiteAssignment.objects.create(project=self.site, employee=self.site_worker, effective_from=date(2020, 1, 1))
        self.remote_pm = self.person('remote_pm', 'projects', 'Project Manager', self.ho)
        ProjectSiteAssignment.objects.create(project=self.remote_site, employee=self.remote_pm, effective_from=date(2020, 1, 1))

    def build_groups(self):
        """The client's initial groups, exactly as in the live structure file (site list narrowed to this test's sites)."""
        data = load()
        rows = data['approval_groups']
        for row in rows:
            if row.get('sites'):
                row['sites'] = [code for code in row['sites'] if code == 'HYD-P04']
        ensure_approval_groups(rows, data['approval_fallback_role'], SetupReport())

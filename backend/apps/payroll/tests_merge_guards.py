"""Guards added when the 4 Dec 2026 payroll work was merged: import file limits, who may read tax settings, statutory edits
once dated revisions exist, and device punches whose clock is off or whose pay period is already signed off."""
import datetime
from datetime import timezone as dt_timezone
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.tests_employee_scope import make_branch
from apps.attendance.models import AttendanceDevice
from apps.attendance.services_device_push import push_punches
from apps.branch.models import State
from apps.payroll.models import PayrollCycle, StatutoryConfig
from apps.payroll.models_statutory_scheme import StatutoryRate
from apps.payroll.services_payroll_import_io import MAX_IMPORT_BYTES, read_tabular_rows
from apps.payroll.services_statutory import record_statutory_revision


class ImportFileLimitTests(SimpleTestCase):
    def test_only_xlsx_and_csv_are_read(self):
        with self.assertRaisesMessage(ValueError, '.xlsx or .csv'):
            read_tabular_rows(SimpleUploadedFile('pay.pdf', b'%PDF-1.4'))

    def test_a_file_over_5_mb_is_refused(self):
        with self.assertRaisesMessage(ValueError, '5 MB'):
            read_tabular_rows(SimpleUploadedFile('pay.csv', b'a' * (MAX_IMPORT_BYTES + 10)))

    def test_a_broken_xlsx_is_a_clear_error_not_a_crash(self):
        with self.assertRaisesMessage(ValueError, 'not a readable .xlsx'):
            read_tabular_rows(SimpleUploadedFile('pay.xlsx', b'not really a spreadsheet'))

    def test_a_csv_still_reads(self):
        rows = read_tabular_rows(SimpleUploadedFile('pay.csv', b'Employee Code,Basic\nE1,100\n'))
        self.assertEqual(rows[0][1]['employee code'], 'E1')


class TaxSettingsAccessTests(TestCase):
    def test_tax_settings_need_payroll_view(self):
        employee = make_user('mg-emp@example.com')
        client = APIClient()
        client.force_authenticate(employee)
        self.assertEqual(client.get('/api/payroll/tax-config/').status_code, 403)
        self.assertEqual(client.post('/api/payroll/tax-config/preview/', {'annual_gross': 600000}, format='json').status_code, 403)
        self.assertEqual(client.get('/api/payroll/statutory/presets/').status_code, 403)


class StatutoryEditAfterRevisionTests(TestCase):
    def test_an_edit_after_a_dated_revision_becomes_a_revision_from_today(self):
        admin = make_user('mg-admin@example.com', role=make_role('mg_admin', permission_codenames=['payroll.view', 'payroll.edit']))
        state, _ = State.objects.get_or_create(code='MGT', defaults={'name': 'Merge Guard State'})
        config = StatutoryConfig.objects.create(state=state, pt_applicable=True, esi_applicable=True, esi_wage_ceiling=Decimal('21000'),
                                                pt_slabs=[{'min': 0, 'max': None, 'amount': 200}])
        record_statutory_revision(config, {}, datetime.date(2026, 4, 1), user=admin)
        client = APIClient()
        client.force_authenticate(admin)
        new_slabs = [{'min': 0, 'max': None, 'amount': 150}]
        response = client.put(f'/api/payroll/statutory/{config.pk}/', {'pt_slabs': new_slabs}, format='json')
        self.assertEqual(response.status_code, 200)
        today_pt = StatutoryRate.objects.get(state=state, scheme__code='PT', effective_from=timezone.localdate())
        self.assertEqual(today_pt.parameters['pt_slabs'], new_slabs)   # what payroll now reads


class DevicePunchClockTests(TestCase):
    def setUp(self):
        branch = make_branch('MG-1', 'Merge Guard Branch')
        self.device = AttendanceDevice.objects.create(code='MGDEV', name='Merge Gate', branch=branch)
        self.employee = make_user('mg-punch@example.com', branch=branch.branch_name, branch_fk=branch, employee_id='MG001')

    def _push(self, punch_id, when):
        return push_punches(self.device, [{'device_punch_id': punch_id, 'employee_code': 'MG001', 'punch_type': 'IN',
                                           'device_time': when}])[0]

    def test_a_punch_from_a_clock_running_ahead_is_rejected(self):
        result = self._push('MG-1', timezone.now() + datetime.timedelta(hours=2))
        self.assertEqual(result.status, 'rejected')

    def test_a_punch_in_a_paid_pay_period_is_rejected(self):
        cycle = PayrollCycle.objects.create(cycle_start=datetime.date(2026, 2, 21), cycle_end=datetime.date(2026, 3, 20),
                                            pay_date=datetime.date(2026, 3, 31), created_by=self.employee)
        PayrollCycle.objects.filter(pk=cycle.pk).update(status=PayrollCycle.STATUS_PAID)
        self.assertEqual(self._push('MG-2', datetime.datetime(2026, 3, 2, 3, 30, tzinfo=dt_timezone.utc)).status, 'rejected')

    def test_a_backlog_punch_in_an_open_period_is_accepted(self):
        self.assertEqual(self._push('MG-3', datetime.datetime(2026, 3, 2, 3, 30, tzinfo=dt_timezone.utc)).status, 'accepted')

"""Payslips on request: employees see only their pay structure, no figures; HR uploads a signed, stamped copy that the employee downloads."""
from __future__ import annotations

from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.payroll.models import EmployeePayslip, PayrollSettings, PayslipRequest
from apps.payroll.tests_payslip_release import _make_payslip
from core.storage import AuthenticatedImageKitStorage, ImageKitStorage

PDF_BYTES = b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n'


class PayslipOnRequestTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        settings_row = PayrollSettings.objects.first() or PayrollSettings()
        settings_row.payslip_access = PayrollSettings.PAYSLIP_ACCESS_ON_REQUEST
        settings_row.save()
        cls.hr = make_user('slipreq_hr@test.com', role=make_role('slipreq_hr', permission_codenames=['payroll.view', 'payroll.edit']),
                           is_superuser=True)
        cls.employee = make_user('slipreq_emp@test.com', employee_id='SRQ001',
                                 role=make_role('slipreq_emp', permission_codenames=['payroll.view_own']))
        cls.payslip = _make_payslip(cls.employee, cls.hr, 3, EmployeePayslip.STATUS_SENT)

    def setUp(self):
        self.employee_client = APIClient()
        self.employee_client.force_authenticate(self.employee)
        self.hr_client = APIClient()
        self.hr_client.force_authenticate(self.hr)

    def test_employee_sees_no_figures_and_cannot_download_the_payslip(self):
        data = self.employee_client.get('/api/payroll/my-payslips/').json()['data']
        self.assertEqual(data['access'], 'on_request')
        row = data['results'][0]
        for figure in ('net_pay', 'gross_earnings', 'total_deductions', 'income_tax', 'basic'):
            self.assertNotIn(figure, row)
        self.assertIn('salary_template', data)
        self.assertEqual(self.employee_client.get(f'/api/payroll/my-payslips/{self.payslip.id}/pdf/').status_code, 403)
        self.assertEqual(self.employee_client.get(f'/api/payroll/payslips/{self.payslip.id}/').status_code, 403)

    def test_request_once_then_hr_uploads_the_signed_copy(self):
        response = self.employee_client.post(f'/api/payroll/my-payslips/{self.payslip.id}/request/', {'reason': 'Bank loan'}, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertNotIn('net_pay', response.json()['data'])
        again = self.employee_client.post(f'/api/payroll/my-payslips/{self.payslip.id}/request/', {}, format='json')
        self.assertEqual(again.status_code, 400)
        request_id = response.json()['data']['id']

        pending = self.hr_client.get('/api/payroll/payslip-requests/?status=pending').json()['data']['results']
        self.assertEqual([row['id'] for row in pending], [request_id])
        self.assertIn('net_pay', pending[0])   # HR still sees it
        self.assertEqual(self.hr_client.get(f'/api/payroll/payslip-requests/{request_id}/payslip-pdf/').status_code, 200)

        upload = SimpleUploadedFile('signed.pdf', PDF_BYTES, content_type='application/pdf')
        with mock.patch.object(ImageKitStorage, '_save', lambda storage, name, content: name):
            issued = self.hr_client.post(f'/api/payroll/payslip-requests/{request_id}/issue/', {'file': upload}, format='multipart')
        self.assertEqual(issued.status_code, 200, issued.content)
        self.assertEqual(PayslipRequest.objects.get(pk=request_id).status, PayslipRequest.STATUS_ISSUED)

        upstream = mock.Mock(headers={'content-type': 'application/pdf'}, iter_content=lambda chunk_size: [PDF_BYTES])
        upstream.raise_for_status = lambda: None
        with mock.patch('apps.payroll.views.file_responses.http_requests.get', return_value=upstream), \
                mock.patch.object(AuthenticatedImageKitStorage, 'url', lambda storage, name: 'https://files.example.com/x'):
            download = self.employee_client.get(f'/api/payroll/my-payslip-requests/{request_id}/file/')
        self.assertEqual(download.status_code, 200)
        self.assertEqual(b''.join(download.streaming_content), PDF_BYTES)

    def test_hr_can_decline_with_a_reason_and_wrong_files_are_refused(self):
        row = PayslipRequest.objects.create(employee=self.employee, payslip=self.payslip)
        bad = SimpleUploadedFile('signed.exe', b'MZ....', content_type='application/x-msdownload')
        self.assertEqual(self.hr_client.post(f'/api/payroll/payslip-requests/{row.id}/issue/', {'file': bad}, format='multipart').status_code, 400)
        self.assertEqual(self.hr_client.post(f'/api/payroll/payslip-requests/{row.id}/reject/', {'note': ''}, format='json').status_code, 400)
        declined = self.hr_client.post(f'/api/payroll/payslip-requests/{row.id}/reject/', {'note': 'Ask at the branch office'}, format='json')
        self.assertEqual(declined.status_code, 200)
        self.assertEqual(self.employee_client.get(f'/api/payroll/my-payslip-requests/{row.id}/file/').status_code, 404)

    def test_employees_cannot_see_the_hr_queue(self):
        self.assertEqual(self.employee_client.get('/api/payroll/payslip-requests/').status_code, 403)

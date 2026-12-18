"""
Contact number, Aadhaar number and Aadhaar card of family members and nominees: typed in the Hire wizard, carried onto the real
employee record, and edited afterwards. The full Aadhaar number must never be sent back.
"""
from __future__ import annotations

from io import BytesIO
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.db import connection
from django.urls import reverse

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, DocumentTypeConfig, EmployeeDocument, EPFNominee, FamilyMember, HireActionDocument, User
from apps.accounts.tests_hire_wizard import _VALID_PNG, HireWizardTestCase, _png_file

AADHAAR = '234567890123'


class FamilyIdentityHireTests(HireWizardTestCase):
    def _family_draft(self, **overrides) -> dict:
        entry = {'id': 'draft-1', 'name': 'Meera Mehta', 'relationship': 'spouse', 'gender': 'female',
                 'contact_number': '9876501234', 'aadhaar_number': '2345 6789 0123', **overrides}
        return {
            **self._valid_full_draft(),
            'family_entries': [entry],
            'nominee_entries': [{'id': 'nominee-1', 'family_member': 'draft-1', 'scheme': 'epf_eps', 'share_percentage': 100}],
        }

    def _upload(self, action, entry_ref='draft-1', document_type='family_aadhaar', content=b'family card'):
        return self.client.post(
            reverse('hire-action-document-list', args=[action.id]),
            {'document_type': document_type, 'entry_ref': entry_ref, 'file': _png_file('meera.png', _VALID_PNG + content)},
            format='multipart',
        )

    def _ready(self, **overrides):
        action = self._set_employment_type(self._create_draft())
        self.assertEqual(self._patch(action, self._family_draft(**overrides)).status_code, 200)
        self._upload_all_required_docs(action)
        return action

    def test_everything_reaches_the_employee_record_on_hire(self):
        action = self._ready()
        self.assertEqual(self._upload(action).status_code, 201)
        response = self._complete(action)
        self.assertIn(response.status_code, (200, 201), response.data)

        employee = User.objects.get(email='arjun.mehta@test.com')
        member = FamilyMember.objects.get(employee=employee)
        self.assertEqual((member.contact_number, member.aadhaar_number), ('9876501234', AADHAAR))
        self.assertTrue(member.aadhaar_document.name)
        self.assertEqual(member.aadhaar_document_name, 'meera.png')
        self.assertEqual(EPFNominee.objects.get(employee=employee).family_member, member)
        # It is the relative's card: it must not appear among the employee's own documents.
        self.assertFalse(EmployeeDocument.objects.filter(user=employee, document_type='family_aadhaar').exists())
        self.assertFalse(HireActionDocument.objects.filter(hire_action=action).exists())

    def test_the_draft_keeps_the_details_for_a_later_visit(self):
        action = self._ready()
        saved = self.client.get(reverse('hire-action-detail', args=[action.id])).data['data']['draft_data']['family_entries'][0]
        self.assertEqual(saved['contact_number'], '9876501234')
        self.assertEqual(saved['aadhaar_number'], '2345 6789 0123')

    def test_number_is_encrypted_in_the_database(self):
        employee = make_user('owner@example.com', role=self.plain_role)
        member = FamilyMember.objects.create(employee=employee, name='Meera', relationship='spouse', aadhaar_number=AADHAAR)
        with connection.cursor() as cursor:
            cursor.execute('SELECT aadhaar_number FROM hrms_family_members WHERE id = %s', [member.pk])
            self.assertNotIn(AADHAAR, cursor.fetchone()[0])

    def test_hire_is_refused_with_a_wrong_number(self):
        for wrong in ({'aadhaar_number': '1234'}, {'contact_number': '12345'}):
            with self.subTest(wrong=wrong):
                action = self._ready(**wrong)
                response = self._complete(action)
                self.assertEqual(response.status_code, 400)
                self.assertIn('Meera Mehta', str(response.data))
                action.delete()

    def test_hire_is_refused_when_the_person_has_no_name(self):
        """Such a person is not created, so their Aadhaar would silently be lost."""
        action = self._ready(name='')
        response = self._complete(action)
        self.assertEqual(response.status_code, 400)
        self.assertIn('family member', str(response.data))

    def test_file_of_a_removed_person_is_dropped_on_hire(self):
        action = self._ready()
        self._upload(action, entry_ref='someone-removed')
        with patch('apps.accounts.services_family_identity._start_cleanup') as cleanup, self.captureOnCommitCallbacks(execute=True):
            self.assertIn(self._complete(action).status_code, (200, 201))
        cleanup.assert_called_once()
        self.assertEqual(FamilyMember.objects.get().aadhaar_document.name, '')

    def test_removing_a_card_from_the_draft_also_removes_the_stored_file(self):
        action = self._create_draft()
        document_id = self._upload(action).data['data']['id']
        with patch('apps.accounts.views_hire._start_cleanup') as cleanup:
            response = self.client.delete(reverse('hire-action-document-detail', args=[action.id, document_id]))
        self.assertEqual(response.status_code, 200, response.data)
        cleanup.assert_called_once()
        self.assertFalse(action.documents.exists())

    def test_upload_needs_to_say_whose_card_it_is(self):
        self.assertEqual(self._upload(self._create_draft(), entry_ref='').status_code, 400)

    def test_family_card_does_not_count_as_the_employees_own(self):
        DocumentTypeConfig.objects.update_or_create(type_key='aadhaar_card', defaults={'label': 'Aadhaar card', 'required': True, 'visible': True})
        cache.clear()
        action = self._set_employment_type(self._create_draft())
        self._patch(action, self._family_draft())
        self._upload(action)
        self.assertEqual(self._complete(action).status_code, 400)

    def test_each_person_keeps_their_own_card(self):
        action = self._create_draft()
        self._upload(action, 'draft-1', content=b'one')
        self._upload(action, 'draft-2', content=b'two')
        self._upload(action, 'draft-1', content=b'one again')
        self.assertEqual(sorted(action.documents.values_list('entry_ref', flat=True)), ['draft-1', 'draft-2'])


class FamilyIdentityAfterHireTests(HireWizardTestCase):
    def setUp(self):
        super().setUp()
        self.employee = make_user('employee@example.com', role=self.plain_role)
        self.hr = make_user('hr.onboarding@example.com', role=make_role('hr_onboarding_test', permission_codenames=['onboarding.edit']))
        self.member = FamilyMember.objects.create(
            employee=self.employee, name='Meera', relationship='spouse', contact_number='9876501234', aadhaar_number=AADHAAR,
        )
        self.detail = reverse('onboarding-family-detail', args=[self.member.pk])
        self.document = reverse('onboarding-family-document', args=[self.member.pk])
        self.client.force_authenticate(user=self.employee)

    def _file(self, name='card.png'):
        return {'file': _png_file(name, _VALID_PNG + b'card')}

    def test_full_number_is_never_returned(self):
        response = self.client.get(reverse('onboarding-family'))
        self.assertNotIn(AADHAAR, response.content.decode())
        self.assertEqual(response.data['data'][0]['aadhaar_masked'], 'XXXX XXXX 0123')

    def test_saving_other_fields_leaves_the_number_alone(self):
        self.assertEqual(self.client.patch(self.detail, {'name': 'Meera M', 'contact_number': '9876501235'}, format='json').status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual((self.member.aadhaar_number, self.member.contact_number), (AADHAAR, '9876501235'))

    def test_masked_or_short_number_is_refused(self):
        for wrong in ('XXXX XXXX 0123', '123'):
            self.assertEqual(self.client.patch(self.detail, {'aadhaar_number': wrong}, format='json').status_code, 400)
        self.member.refresh_from_db()
        self.assertEqual(self.member.aadhaar_number, AADHAAR)

    def test_upload_then_view_is_recorded(self):
        response = self.client.post(self.document, self._file(), format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['data']['aadhaar_document_name'], 'card.png')
        stored = MagicMock(headers={'content-type': 'image/png'})
        stored.iter_content.return_value = BytesIO(b'bytes')
        with patch('apps.accounts.views_family_documents.http_requests.get', return_value=stored):
            self.assertEqual(self.client.get(self.document).status_code, 200)
        self.assertEqual(
            set(AuditLog.objects.filter(object_id=str(self.member.pk)).values_list('action', flat=True)),
            {'document_uploaded', 'document_viewed'},
        )

    def test_wrong_file_type_is_refused(self):
        bad = {'file': _png_file('card.exe', b'MZ not an image')}
        self.assertEqual(self.client.post(self.document, bad, format='multipart').status_code, 400)

    def test_another_employee_cannot_reach_it(self):
        self.client.force_authenticate(user=make_user('other@example.com', role=self.plain_role))
        self.assertEqual(self.client.get(self.document).status_code, 404)
        self.assertEqual(self.client.post(self.document, self._file(), format='multipart').status_code, 404)
        hr_url = reverse('onboarding-employee-family-document', args=[self.employee.pk, self.member.pk])
        self.assertEqual(self.client.get(hr_url).status_code, 403)

    def test_hr_can_upload_but_only_for_the_right_employee(self):
        self.client.force_authenticate(user=self.hr)
        right = reverse('onboarding-employee-family-document', args=[self.employee.pk, self.member.pk])
        wrong = reverse('onboarding-employee-family-document', args=[self.hr.pk, self.member.pk])
        self.assertEqual(self.client.post(right, self._file(), format='multipart').status_code, 200)
        self.assertEqual(self.client.post(wrong, self._file(), format='multipart').status_code, 404)

    def test_employee_is_locked_after_onboarding(self):
        self.employee.onboarding_status = User.ONBOARDING_COMPLETE
        self.employee.save(update_fields=['onboarding_status'])
        self.assertEqual(self.client.post(self.document, self._file(), format='multipart').status_code, 403)

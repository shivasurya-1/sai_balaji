"""Hire and Edit record drafts are stored encrypted: no PAN, Aadhaar or bank number in plain text in the database."""
from django.db import connection
from django.test import TestCase

from apps.accounts.factories import make_user
from apps.accounts.models_edit_draft import EmployeeEditDraft


class DraftEncryptionTests(TestCase):
    def test_edit_draft_is_ciphertext_in_the_database_and_reads_back(self):
        employee = make_user('draftenc@example.com', employee_id='DE001')
        draft = EmployeeEditDraft.objects.create(employee=employee, created_by=employee,
                                                 data={'pan_number': 'ABCDE1234F', 'account_number': '000111222333'})
        with connection.cursor() as cursor:
            cursor.execute(f'SELECT data FROM {EmployeeEditDraft._meta.db_table} WHERE id = %s', [draft.pk])
            raw = cursor.fetchone()[0]
        self.assertNotIn('ABCDE1234F', raw)
        self.assertNotIn('000111222333', raw)
        self.assertEqual(EmployeeEditDraft.objects.get(pk=draft.pk).data['pan_number'], 'ABCDE1234F')

    def test_empty_and_legacy_plaintext_values_read_as_dicts(self):
        employee = make_user('draftenc2@example.com', employee_id='DE002')
        draft = EmployeeEditDraft.objects.create(employee=employee, created_by=employee)
        self.assertEqual(EmployeeEditDraft.objects.get(pk=draft.pk).data, {})
        with connection.cursor() as cursor:   # a row written before the column was encrypted
            cursor.execute(f'UPDATE {EmployeeEditDraft._meta.db_table} SET data = %s WHERE id = %s', ['{"step": 2}', draft.pk])
        self.assertEqual(EmployeeEditDraft.objects.get(pk=draft.pk).data, {'step': 2})

"""Employee documents are verified by Branch Admin, then Admin, then SuperAdmin, each a different person."""
from django.core.files.base import ContentFile
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.models import AuditLog, EmployeeDocument, Position
from apps.accounts.tests_data_scope import _branch
from core.access import SCOPE_COMPANY, current_seat

_count = [0]


def _person(**extra):
    _count[0] += 1
    return make_user(f'docappr{_count[0]}@example.com', employee_id=f'DA{_count[0]:04d}', **extra)


def _client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


class DocumentThreeLevelApprovalTests(TestCase):
    def setUp(self):
        branch, other = _branch('Docappr Branch'), _branch('Docappr Other')
        branch_role = make_role('docappr_branch_admin', permission_codenames=['documents.verify_branch'], can_manage_branch=True)
        self.branch_admin = _person(role=branch_role, branch=branch.branch_name, branch_fk=branch)
        self.other_branch_admin = _person(role=branch_role, branch=other.branch_name, branch_fk=other)
        self.admin = _person(role=make_role('docappr_admin', permission_codenames=['documents.verify_admin']))
        Position.objects.filter(pk=current_seat(self.admin).pk).update(data_scope=SCOPE_COMPANY)
        self.superadmin = _person(is_superuser=True)
        self.employee = _person(branch=branch.branch_name, branch_fk=branch)
        self.doc = EmployeeDocument.objects.create(user=self.employee, document_type='pan_card', file_name='pan.pdf', file_size=10)
        self.doc.file.save('pan.pdf', ContentFile(b'%PDF-1.4 fake'), save=True)

    def _decide(self, user, decision='approve', note=''):
        return _client(user).post(f'/api/document-approvals/{self.doc.id}/decide/', {'decision': decision, 'note': note},
                                  format='json')

    def test_three_levels_in_order_verify_the_document(self):
        self.assertEqual(self._decide(self.admin).status_code, 403)              # Branch Admin first
        self.assertEqual(self._decide(self.other_branch_admin).status_code, 404)  # not their branch
        self.assertEqual([d['id'] for d in _client(self.branch_admin).get('/api/document-approvals/').json()['data']['results']],
                         [self.doc.id])
        self.assertEqual(self._decide(self.branch_admin).status_code, 200)
        self.assertEqual(self._decide(self.superadmin).status_code, 403)         # Admin before SuperAdmin
        self.assertEqual(self._decide(self.admin).status_code, 200)
        self.doc.refresh_from_db()
        self.assertEqual((self.doc.approval_stage, self.doc.verification_status), (2, 'pending'))
        done = self._decide(self.superadmin)
        self.assertEqual(done.status_code, 200, done.content)
        self.doc.refresh_from_db()
        self.assertEqual((self.doc.verification_status, self.doc.verified_by_id), ('verified', self.superadmin.id))
        self.assertEqual(AuditLog.objects.filter(module='documents', object_id=str(self.doc.id)).count(), 3)

    def test_superadmin_signs_only_the_final_level_and_one_person_signs_once(self):
        self.assertEqual(self._decide(self.superadmin).status_code, 403)         # not as Branch Admin
        both = _person(role=make_role('docappr_both', permission_codenames=['documents.verify_branch', 'documents.verify_admin']))
        Position.objects.filter(pk=current_seat(both).pk).update(data_scope=SCOPE_COMPANY)
        self.assertEqual(self._decide(both).status_code, 200)
        self.assertEqual(self._decide(both).status_code, 409)                    # a different person for level 2

    def test_send_back_restarts_the_chain(self):
        self._decide(self.branch_admin)
        self.assertEqual(self._decide(self.admin, 'send_back').status_code, 409)  # a note is needed
        self.assertEqual(self._decide(self.admin, 'send_back', 'Name does not match').status_code, 200)
        self.doc.refresh_from_db()
        self.assertEqual((self.doc.verification_status, self.doc.approval_stage), ('needs_correction', 0))
        self.assertEqual(_client(self.branch_admin).get('/api/document-approvals/').json()['data']['count'], 0)

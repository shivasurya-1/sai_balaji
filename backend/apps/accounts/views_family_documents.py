"""
The Aadhaar card file of a saved family member.

GET/POST  /onboarding/family/<pk>/document/                        the employee's own family
GET/POST  /onboarding/employees/<user_id>/family/<pk>/document/    HR, for someone in their scope (onboarding.edit)

Uploads made inside the Hire wizard go through the hire action's own documents instead, because the family member does not
exist until the person is hired.
"""
from __future__ import annotations

import logging

import requests as http_requests
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import StreamingHttpResponse
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, FamilyMember, User
from apps.accounts.serializers import EmployeeDocumentSerializer
from apps.accounts.services_family_identity import store_aadhaar_file
from apps.accounts.views_family_nomination import _SELF_LOCKED_MSG, _self_locked, family_dict
from core.responses import error, first_error, get_client_ip, success
from core.storage import StorageUnavailable

logger = logging.getLogger(__name__)

_STORAGE_TIMEOUT_SECONDS = 30


class FamilyAadhaarFileSerializer(serializers.Serializer):
    file = serializers.FileField()

    # The same type, content and 5 MB rules as every other employee document.
    validate_file = EmployeeDocumentSerializer.validate_file


class _FamilyDocumentView(APIView):
    """Shared by both routes; a subclass only decides whose family it is and who may change it."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def _employee(self, request: Request, user_id: str | None, is_write: bool):
        """(employee, None) or (None, the refusal)."""
        raise NotImplementedError

    def _member(self, request: Request, user_id: str | None, pk: str, is_write: bool):
        employee, refusal = self._employee(request, user_id, is_write)
        if refusal:
            return None, refusal
        try:
            member = FamilyMember.objects.select_related('employee').filter(pk=pk, employee=employee).first()
        except DjangoValidationError:   # not a real id
            member = None
        if member is None:
            return None, error('Family member not found.', http_status=status.HTTP_404_NOT_FOUND)
        return member, None

    def post(self, request: Request, pk: str, user_id: str | None = None):
        member, refusal = self._member(request, user_id, pk, is_write=True)
        if refusal:
            return refusal
        serializer = FamilyAadhaarFileSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        try:
            store_aadhaar_file(member, serializer.validated_data['file'])
        except StorageUnavailable:
            return error('The file storage did not respond in time, so nothing was saved. Please upload the file again.',
                         http_status=status.HTTP_503_SERVICE_UNAVAILABLE)
        self._audit(request, member, 'document_uploaded')
        return success('Aadhaar card uploaded.', data=family_dict(member))

    def get(self, request: Request, pk: str, user_id: str | None = None):
        member, refusal = self._member(request, user_id, pk, is_write=False)
        if refusal:
            return refusal
        if not member.aadhaar_document:
            return error('Document not found.', http_status=status.HTTP_404_NOT_FOUND)
        try:
            stored = http_requests.get(member.aadhaar_document.url, stream=True, timeout=_STORAGE_TIMEOUT_SECONDS)
            stored.raise_for_status()
        except http_requests.RequestException as exc:
            logger.error('Family document storage fetch failed member=%s: %s', member.pk, type(exc).__name__)
            return error('File temporarily unavailable.', http_status=status.HTTP_502_BAD_GATEWAY)
        self._audit(request, member, 'document_viewed')   # only once the file was really fetched
        is_pdf = member.aadhaar_document_name.lower().endswith('.pdf')
        content_type = 'application/pdf' if is_pdf else stored.headers.get('content-type', 'application/octet-stream')
        response = StreamingHttpResponse(stored.iter_content(chunk_size=8192), content_type=content_type)
        response['Content-Disposition'] = 'inline'
        response['Cache-Control'] = 'no-store'
        return response

    @staticmethod
    def _audit(request: Request, member: FamilyMember, action: str) -> None:
        AuditLog.objects.create(
            user=request.user, action=action, module='accounts', object_id=str(member.pk),
            changes={'document_type': 'family_aadhaar', 'document_owner': member.employee.email, 'relationship': member.relationship},
            branch=member.employee.branch or '', ip_address=get_client_ip(request),
        )


class FamilyMemberDocumentView(_FamilyDocumentView):
    def _employee(self, request: Request, user_id: str | None, is_write: bool) -> tuple[User | None, object]:
        if is_write and _self_locked(request.user):
            return None, error(_SELF_LOCKED_MSG, http_status=status.HTTP_403_FORBIDDEN)
        return request.user, None


class HREmployeeFamilyMemberDocumentView(_FamilyDocumentView):
    def _employee(self, request: Request, user_id: str | None, is_write: bool) -> tuple[User | None, object]:
        from apps.accounts.views_onboarding_hr import _resolve_onboarding_target
        return _resolve_onboarding_target(request, user_id)

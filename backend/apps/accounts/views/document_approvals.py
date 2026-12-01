"""Three-level document approval (Branch Admin -> Admin -> SuperAdmin).

GET  /api/document-approvals/                 documents waiting for the signed-in person's level (paginated)
GET  /api/document-approvals/<doc_id>/        one document with its approval steps
POST /api/document-approvals/<doc_id>/decide/ {decision: 'approve' | 'send_back', note}"""
import logging

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, EmployeeDocument
from apps.accounts.models_document_approval import DocumentApprovalStep
from apps.accounts.services_document_approval import (
    LEVEL_NAMES, DocumentApprovalError, approve, next_level, refusal, send_back, waiting_for,
)
from core.access import employee_in_scope
from core.pagination import paginate, paginated_data
from core.responses import error, get_client_ip, success

logger = logging.getLogger(__name__)


class DocumentApprovalStepSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source='actor.full_name', read_only=True, default='')
    level_name = serializers.SerializerMethodField()

    class Meta:
        model = DocumentApprovalStep
        fields = ['id', 'level', 'level_name', 'decision', 'actor_name', 'note', 'is_current', 'created_at']

    def get_level_name(self, obj) -> str:
        return LEVEL_NAMES.get(obj.level, '')


class DocumentForApprovalSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='user.full_name', read_only=True)
    employee_code = serializers.CharField(source='user.employee_id', read_only=True)
    branch = serializers.CharField(source='user.branch', read_only=True)
    document_type_display = serializers.SerializerMethodField()
    waiting_for = serializers.SerializerMethodField()
    file_path = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeDocument
        fields = ['id', 'employee_name', 'employee_code', 'branch', 'document_type', 'document_type_display', 'file_name',
                  'uploaded_at', 'verification_status', 'verification_note', 'approval_stage', 'waiting_for', 'file_path']

    def get_file_path(self, obj) -> str:
        """API path (under /api) that streams the file; opening it is audit-logged."""
        return f'/onboarding/documents/{obj.pk}/'

    def get_document_type_display(self, obj) -> str:
        from core.cache_service import DocumentTypeConfigCacheService
        return DocumentTypeConfigCacheService.label_for(obj.document_type)

    def get_waiting_for(self, obj) -> str:
        level = next_level(obj)
        return LEVEL_NAMES[level] if level else ''


class DocumentApprovalListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        page_obj, paginator = paginate(waiting_for(request.user), request)
        return success('Documents waiting for your approval.',
                       paginated_data(paginator, page_obj, DocumentForApprovalSerializer(page_obj.object_list, many=True).data))


def _document_for(request, doc_id):
    document = get_object_or_404(EmployeeDocument.objects.select_related('user'), pk=doc_id)
    if document.user_id != request.user.id and not employee_in_scope(request.user, document.user):
        return None
    return document


class DocumentApprovalDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, doc_id):
        document = _document_for(request, doc_id)
        if document is None:
            return error('Document not found.', http_status=404)
        data = DocumentForApprovalSerializer(document).data
        data['steps'] = DocumentApprovalStepSerializer(document.approval_steps.select_related('actor'), many=True).data
        data['can_decide'] = refusal(request.user, document) is None
        return success('Document approval.', data)


class DocumentApprovalDecideView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, doc_id):
        document = _document_for(request, doc_id)
        if document is None:
            return error('Document not found.', http_status=404)
        decision = str(request.data.get('decision', ''))
        note = str(request.data.get('note', '')).strip()
        try:
            if decision == 'approve':
                level = approve(document, request.user, note)
            elif decision == 'send_back':
                level = send_back(document, request.user, note)
            else:
                return error('decision must be "approve" or "send_back".')
        except DocumentApprovalError as exc:
            return error(str(exc), http_status=403 if 'waiting for' in str(exc) or 'outside' in str(exc) else 409)
        AuditLog.objects.create(user=request.user, action=f'document_{decision}', module='documents', object_id=str(document.id),
                                changes={'level': level, 'level_name': LEVEL_NAMES[level], 'note': note,
                                         'employee': str(document.user_id)},
                                branch=document.user.branch or '', ip_address=get_client_ip(request))
        document.refresh_from_db()
        message = ('Document verified.' if document.verification_status == EmployeeDocument.VERIFICATION_VERIFIED
                   else 'Approved; sent to the next level.' if decision == 'approve' else 'Document sent back for correction.')
        return success(message, DocumentForApprovalSerializer(document).data)

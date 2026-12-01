"""Three-level approval of employee documents: Branch Admin -> Admin -> SuperAdmin.

A document is 'verified' only after all three levels pass. Each level needs a different person, so one account cannot
approve a document alone. Sending a document back at any level marks it 'needs_correction' and restarts the chain."""
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import EmployeeDocument
from apps.accounts.models_document_approval import DocumentApprovalStep
from core.access import employee_in_scope
from core.permissions import has_perm

LEVEL_BRANCH_ADMIN, LEVEL_ADMIN, LEVEL_SUPERADMIN = 1, 2, 3
LEVEL_NAMES = {LEVEL_BRANCH_ADMIN: 'Branch Admin', LEVEL_ADMIN: 'Admin', LEVEL_SUPERADMIN: 'SuperAdmin'}
LEVEL_PERMISSIONS = {LEVEL_BRANCH_ADMIN: 'documents.verify_branch', LEVEL_ADMIN: 'documents.verify_admin'}


class DocumentApprovalError(ValueError):
    pass


def next_level(document) -> int | None:
    """The level waiting for a decision, or None when the document is verified or sent back."""
    if document.verification_status != EmployeeDocument.VERIFICATION_PENDING:
        return None
    return document.approval_stage + 1 if document.approval_stage < LEVEL_SUPERADMIN else None


def qualifies_for_level(user, level: int) -> bool:
    """SuperAdmin signs only the final level; the first two need a Branch Admin / Admin seat (a superuser holds every
    permission, so without this one SuperAdmin could fill two of the three levels)."""
    if level == LEVEL_SUPERADMIN:
        return bool(user.is_superuser)
    return not user.is_superuser and has_perm(user, LEVEL_PERMISSIONS[level])


def _already_signed(user, document) -> bool:
    return document.approval_steps.filter(is_current=True, actor=user, decision=DocumentApprovalStep.DECISION_APPROVED).exists()


def refusal(user, document) -> str | None:
    """Why this user cannot decide this document now, or None when they can."""
    level = next_level(document)
    if level is None:
        return 'This document is not waiting for approval.'
    if document.user_id == user.id:
        return 'You cannot approve your own document.'
    if not qualifies_for_level(user, level):
        return f'This document is waiting for {LEVEL_NAMES[level]} approval.'
    if not employee_in_scope(user, document.user):
        return 'This employee is outside your branch or region.'
    if _already_signed(user, document):
        return 'You already approved an earlier level; a different person must approve this one.'
    return None


def approve(document, user, note: str = '') -> int:
    """Pass the waiting level. Returns the level passed; the third one verifies the document."""
    with transaction.atomic():
        document = EmployeeDocument.objects.select_for_update().get(pk=document.pk)
        reason = refusal(user, document)
        if reason:
            raise DocumentApprovalError(reason)
        level = document.approval_stage + 1
        DocumentApprovalStep.objects.create(document=document, level=level, actor=user, note=note[:500],
                                            decision=DocumentApprovalStep.DECISION_APPROVED)
        document.approval_stage = level
        fields = ['approval_stage', 'updated_at']
        if level == LEVEL_SUPERADMIN:
            document.verification_status = EmployeeDocument.VERIFICATION_VERIFIED
            document.verification_note = note[:500]
            document.verified_by, document.verified_at = user, timezone.now()
            fields += ['verification_status', 'verification_note', 'verified_by', 'verified_at']
        document.save(update_fields=fields)
    return level


def send_back(document, user, note: str, *, any_reviewer: bool = False) -> int:
    """Return the document for correction (a note is required); the chain restarts. The approver at the waiting level
    can do this, and so can an onboarding reviewer (any_reviewer, checked by the caller): flagging a problem never
    approves anything."""
    if not note.strip():
        raise DocumentApprovalError('Say what needs correcting.')
    with transaction.atomic():
        document = EmployeeDocument.objects.select_for_update().get(pk=document.pk)
        reason = refusal(user, document)
        if any_reviewer and next_level(document) is not None and document.user_id != user.id:
            reason = None
        if reason and not reason.startswith('You already approved'):
            raise DocumentApprovalError(reason)
        level = document.approval_stage + 1
        document.approval_steps.filter(is_current=True).update(is_current=False)
        DocumentApprovalStep.objects.create(document=document, level=level, actor=user, note=note[:500], is_current=False,
                                            decision=DocumentApprovalStep.DECISION_SENT_BACK)
        document.verification_status = EmployeeDocument.VERIFICATION_NEEDS_CORRECTION
        document.verification_note = note[:500]
        document.approval_stage = 0
        document.verified_by, document.verified_at = user, timezone.now()
        document.save(update_fields=['verification_status', 'verification_note', 'approval_stage', 'verified_by',
                                     'verified_at', 'updated_at'])
    return level


def waiting_for(user):
    """Documents waiting at a level this user can decide (scope and the different-person rule are checked per row)."""
    from apps.accounts.models import User
    from core.access import employees_in_scope

    stages = [level - 1 for level in (LEVEL_BRANCH_ADMIN, LEVEL_ADMIN, LEVEL_SUPERADMIN) if qualifies_for_level(user, level)]
    if not stages:
        return EmployeeDocument.objects.none()
    signed = DocumentApprovalStep.objects.filter(actor=user, is_current=True, decision=DocumentApprovalStep.DECISION_APPROVED)
    return (EmployeeDocument.objects.select_related('user')
            .filter(verification_status=EmployeeDocument.VERIFICATION_PENDING, approval_stage__in=stages,
                    user__in=User.objects.filter(employees_in_scope(user)))
            .exclude(user=user).exclude(pk__in=signed.values('document_id'))
            .order_by('uploaded_at'))

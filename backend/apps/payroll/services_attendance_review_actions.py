"""Submitting a run's attendance in "HR only" mode (PayrollSettings.approval_levels == HR).

Called from the existing approve-attendance endpoint (views/cycle_attendance_approval.AttendanceApprovalView): with no manager
sign-off, Admin or HR reviews and corrects attendance in the run's Approval step and then submits it here, which approves the
run's attendance so payroll can be computed. Days are corrected through the HR attendance editor (apps.attendance records/
endpoints, audited there); after submit they are locked for the run (services_hr_record_write).
"""
from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import AuditLog
from apps.payroll.models import PayrollCycle, PayrollSettings

logger = logging.getLogger(__name__)


class ReviewActionError(Exception):
    def __init__(self, message: str, http_status: int = 400):
        super().__init__(message)
        self.message = message
        self.http_status = http_status


def submit_attendance(actor, cycle: PayrollCycle, note: str = '', ip_address=None) -> PayrollCycle:
    """Admin / HR approves the run's attendance: status -> attendance approved, approver and time recorded, audited."""
    from apps.payroll.engine.legacy import _eligible_employees_qs

    now = timezone.now()
    with transaction.atomic():
        claimed = PayrollCycle.objects.filter(pk=cycle.pk, status=PayrollCycle.STATUS_ATTENDANCE_PENDING).update(
            status=PayrollCycle.STATUS_ATTENDANCE_APPROVED, attendance_approved_by_l2=actor,
            attendance_l2_approved_at=now, hr_self_approved_at=now, updated_at=now,
        )
        if not claimed:
            raise ReviewActionError('Attendance for this run is not waiting to be submitted.', 409)
        AuditLog.objects.create(
            user=actor, action='payroll_attendance_submitted_by_hr', module='payroll', object_id=str(cycle.id),
            changes={
                'approval_levels': PayrollSettings.APPROVAL_HR, 'note': note,
                'employees': _eligible_employees_qs(cycle).count(),
            },
            branch=cycle.branch.branch_name if cycle.branch_id else '', ip_address=ip_address,
        )
    logger.info('Cycle %s: attendance submitted by %s', cycle.id, actor.pk)
    cycle.refresh_from_db()
    return cycle

"""
Phase 6B Task E.3 — the device punch push ingestion logic: idempotency
(device + device_punch_id), clock-skew recording (device_time vs
received_at), and unknown-employee handling. Creates real
`AttendancePunch` rows with `source='biometric'` (or the device's own
type) exactly like any other punch — no second punch pipeline.

Unknown-employee rows are recorded as `rejected` `DevicePunchLog` entries
with a clear reason, NOT routed into `InvalidPunch` — Explore confirmed
`InvalidPunch` is created lazily by HR acting on an already-flagged
`AttendancePunch` (`get_invalid_punches()`), not at ingestion time for a
punch that was never created because the employee code didn't resolve.
Wiring unknown-device-employee rows into that existing review queue is
left as a documented follow-up (see PHASE6B_REPORT.md) rather than
reshaping `InvalidPunch`'s own contract to fit a use case it wasn't built
for.
"""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from apps.attendance.models_device import DevicePunchLog


class DevicePushResult:
    __slots__ = ('device_punch_id', 'status', 'reason')

    def __init__(self, device_punch_id, status, reason=''):
        self.device_punch_id = device_punch_id
        self.status = status
        self.reason = reason

    def as_dict(self):
        return {'device_punch_id': self.device_punch_id, 'status': self.status, 'reason': self.reason}


# What a device is told. Deliberately generic: no dates, no account state, and "unknown" is the same answer whether the code
# does not exist or belongs to another branch, so a device cannot probe who works where.
REJECT_UNKNOWN_EMPLOYEE = 'unknown_employee'
REJECT_NOT_ELIGIBLE = 'not_eligible'
REJECT_BAD_CLOCK = 'bad_clock'
# Devices store punches while offline and send them later, so the device's own time is used; but a clock that reset or
# runs ahead must not write attendance into the future or into a pay period whose attendance is already signed off.
# Such rows are kept as rejected log entries for HR to see (and enter by hand if genuine).
MAX_CLOCK_AHEAD_SECONDS = 10 * 60


def _in_signed_off_pay_period(employee, punch_date) -> bool:
    """True if a payroll cycle covering `punch_date` for this employee's branch (or all branches) is past attendance
    approval: approved, processing, payslips out, paid or closed."""
    from django.db.models import Q

    from apps.payroll.models import PayrollCycle
    signed_off = [PayrollCycle.STATUS_ATTENDANCE_APPROVED, PayrollCycle.STATUS_PROCESSING, PayrollCycle.STATUS_PAYSLIPS_GENERATED,
                  PayrollCycle.STATUS_QUERY_WINDOW_OPEN, PayrollCycle.STATUS_PAID, PayrollCycle.STATUS_CLOSED]
    return (PayrollCycle.objects.filter(cycle_start__lte=punch_date, cycle_end__gte=punch_date, status__in=signed_off)
            .filter(Q(branch__isnull=True) | Q(branch_id=employee.branch_fk_id)).exists())


def device_serves(employee, device, on_date) -> bool:
    """A project-site device serves the workers assigned to that project on `on_date` (unskilled labour at the site); any
    other device serves the employees of its own branch (skilled staff at the branch office)."""
    if device.project_id is not None:
        from apps.hrms.services_project_sites import current_project
        project = current_project(employee, on_date)
        return project is not None and project.pk == device.project_id
    return _in_device_branch(employee, device)


def _in_device_branch(employee, device) -> bool:
    """A device only serves the employees of the branch it is assigned to. A device with no branch serves nobody."""
    branch = device.branch
    if branch is None:
        return False
    if employee.branch_fk_id is not None:
        return employee.branch_fk_id == branch.pk
    name = (employee.branch or '').strip().lower()
    return bool(name) and name == (branch.branch_name or '').strip().lower()


def _reject(device, row: dict, device_time, skew_seconds: int, *, internal: str, told: str) -> DevicePushResult:
    """Keep the row as a rejected log entry (with the internal reason, which holds no personal detail) and tell the device
    only the generic code."""
    DevicePunchLog.objects.create(
        device=device, device_punch_id=row['device_punch_id'], employee_code_raw=row['employee_code'],
        status='rejected', reject_reason=internal, device_time=device_time, clock_skew_seconds=skew_seconds,
    )
    return DevicePushResult(row['device_punch_id'], 'rejected', told)


def resolve_device_employee(device, code):
    """The person a device punch belongs to. A device sends the ID it registered the person under, which is often not their
    HRMS employee code (an existing thumb kept its old number, or the device only takes numbers), so the device's own
    registration list is checked first; the employee code is the fallback for devices registered by code."""
    from apps.accounts.models import User
    from apps.attendance.models_device_enrollment import DeviceEnrollment

    code = str(code or '').strip()
    if not code:
        return None
    enrollment = (
        DeviceEnrollment.objects
        .filter(device=device, device_user_id=code, status__in=DeviceEnrollment.LIVE_STATUSES)
        .select_related('employee', 'employee__branch_fk').first()
    )
    if enrollment is not None:
        return enrollment.employee
    people = User.objects.select_related('branch_fk')
    # Someone renumbered (a temporary worker who became an employee) may still be registered on the device under the old ID.
    return people.filter(employee_id=code).first() or people.filter(legacy_employee_code=code).first()


def push_punches(device, rows: list[dict]) -> list[DevicePushResult]:
    """`rows`: [{'device_punch_id', 'employee_code', 'punch_type', 'device_time'}, ...].
    Returns one DevicePushResult per row, in order.

    A punch is accepted only for an ACTIVE employee of the device's own branch whose Employment Stage allows punching (not
    Pre-Joining, no joining date, or past an approved last working day: the same rule as a web punch)."""
    from apps.accounts.services_lifecycle_status import ACTION_PUNCH, STAGE_PRE_JOINING, STAGE_TERMINATED, blocked_stage
    from apps.attendance.models import AttendancePunch

    results = []
    for row in rows:
        device_punch_id = row['device_punch_id']
        if DevicePunchLog.objects.filter(device=device, device_punch_id=device_punch_id).exists():
            results.append(DevicePushResult(device_punch_id, 'duplicate', 'Already pushed by this device.'))
            continue

        employee = resolve_device_employee(device, row['employee_code'])
        received_at = timezone.now()
        device_time = row['device_time']
        skew_seconds = int((received_at - device_time).total_seconds())

        if skew_seconds < -MAX_CLOCK_AHEAD_SECONDS:
            results.append(_reject(device, row, device_time, skew_seconds, internal='clock_ahead', told=REJECT_BAD_CLOCK))
            continue
        if employee is None:
            results.append(_reject(device, row, device_time, skew_seconds, internal='unknown_employee', told=REJECT_UNKNOWN_EMPLOYEE))
            continue
        punch_date = (timezone.localtime(device_time) if timezone.is_aware(device_time) else device_time).date()
        if not device_serves(employee, device, punch_date):
            if device.project_id is not None:
                reason = 'not_assigned_to_project'
            else:
                reason = 'device_has_no_branch' if device.branch is None else 'wrong_branch'
            results.append(_reject(device, row, device_time, skew_seconds, internal=reason, told=REJECT_UNKNOWN_EMPLOYEE))
            continue
        if not employee.is_active:
            results.append(_reject(device, row, device_time, skew_seconds, internal='inactive_employee', told=REJECT_NOT_ELIGIBLE))
            continue
        stage = blocked_stage(employee, ACTION_PUNCH)
        if stage is not None:
            internal = {STAGE_PRE_JOINING: 'pre_joining', STAGE_TERMINATED: 'terminated'}.get(stage, 'no_joining_date')
            results.append(_reject(device, row, device_time, skew_seconds, internal=internal, told=REJECT_NOT_ELIGIBLE))
            continue
        if _in_signed_off_pay_period(employee, punch_date):
            results.append(_reject(device, row, device_time, skew_seconds, internal='pay_period_signed_off', told=REJECT_BAD_CLOCK))
            continue

        with transaction.atomic():
            punch = AttendancePunch.objects.create(
                employee=employee, branch=device.branch, punch_type=row['punch_type'],
                punched_at=device_time, device_time=device_time, source='biometric',
                device_id=device.code, device_name=device.name,
            )
            DevicePunchLog.objects.create(
                device=device, device_punch_id=device_punch_id, employee_code_raw=row['employee_code'],
                punch=punch, status='accepted', device_time=device_time, clock_skew_seconds=skew_seconds,
            )
        try:
            from apps.attendance.services_attendance import AttendanceProcessorService
            AttendanceProcessorService.process_day(employee, punch_date)
        except Exception:
            import logging
            logging.getLogger(__name__).exception(
                'Device push: AttendanceProcessorService.process_day failed for %s on %s',
                employee.pk, punch_date,
            )
        device.last_seen_at = received_at
        device.save(update_fields=['last_seen_at'])
        results.append(DevicePushResult(device_punch_id, 'accepted'))

    return results

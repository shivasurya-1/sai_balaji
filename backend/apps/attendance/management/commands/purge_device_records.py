"""
Management command: purge_device_records

Retention for biometric device data (requirements 3.4): an enrolment is deleted 1 year after it was removed (the
employee left, or the device was cancelled), and device inbox messages after DeviceInboxMessage.INBOX_RETENTION_DAYS.
Safe to run daily; `--dry-run` only counts.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.attendance.models_device_enrollment import DeviceEnrollment, DeviceInboxMessage

logger = logging.getLogger(__name__)

ENROLLMENT_RETENTION_DAYS = 365


class Command(BaseCommand):
    help = 'Delete biometric enrolments removed over a year ago and old device inbox messages.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Only count what would be deleted.')

    def handle(self, *args, **options):
        from apps.hrms.models_leave_rules import LeaveRuleSettings

        now = timezone.now()
        retention_days = LeaveRuleSettings.current().biometric_retention_days or ENROLLMENT_RETENTION_DAYS
        enrollments = DeviceEnrollment.objects.filter(
            status=DeviceEnrollment.STATUS_REMOVED, removed_at__lt=now - timedelta(days=retention_days),
        )
        inbox = DeviceInboxMessage.objects.filter(
            received_at__lt=now - timedelta(days=DeviceInboxMessage.INBOX_RETENTION_DAYS),
        )
        if options['dry_run']:
            self.stdout.write(f'Would delete {enrollments.count()} enrolment(s) and {inbox.count()} inbox message(s).')
            return
        enrollment_count, _ = enrollments.delete()
        inbox_count, _ = inbox.delete()
        logger.info('Purged %s device enrolment(s) and %s inbox message(s)', enrollment_count, inbox_count)
        self.stdout.write(f'Deleted {enrollment_count} enrolment(s) and {inbox_count} inbox message(s).')

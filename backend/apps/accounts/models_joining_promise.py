import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.encrypted_fields import EncryptedCharField


class JoiningPromise(models.Model):
    """Something management promised a person when they joined ("a pay rise after 6 months"), so HR is reminded before it is due.

    For HR and Admin only: the employee never sees it in the app. What was promised and the closing note are stored encrypted,
    because they usually carry a pay figure.
    """
    KIND_PAY_RISE = 'pay_rise'
    KIND_WORK_LOCATION = 'work_location'
    KIND_PROMOTION = 'promotion'
    KIND_OTHER = 'other'
    KIND_CHOICES = [
        (KIND_PAY_RISE, 'Pay rise'),
        (KIND_WORK_LOCATION, 'Change of work location'),
        (KIND_PROMOTION, 'Promotion or new role'),
        (KIND_OTHER, 'Other promise'),
    ]

    STATUS_OPEN = 'open'
    STATUS_KEPT = 'kept'
    STATUS_DROPPED = 'dropped'
    STATUS_CHOICES = [(STATUS_OPEN, 'Open'), (STATUS_KEPT, 'Done'), (STATUS_DROPPED, 'Not going ahead')]

    MIN_MONTHS = 1
    MAX_MONTHS = 60
    MAX_TEXT_LENGTH = 300

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='joining_promises')
    kind = models.CharField(max_length=20, choices=KIND_CHOICES)
    details = EncryptedCharField(max_length=2000)   # room for MAX_TEXT_LENGTH characters once encrypted
    months = models.PositiveSmallIntegerField(validators=[MinValueValidator(MIN_MONTHS), MaxValueValidator(MAX_MONTHS)])
    # Joining date + months, unless HR moved it (is_date_moved): then it no longer follows the joining date.
    due_date = models.DateField()
    is_date_moved = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_OPEN)
    note = EncryptedCharField(max_length=2000, blank=True, default='')
    # When the two reminders went out, so each is sent once. Cleared when the due date changes.
    early_reminder_on = models.DateField(null=True, blank=True)
    due_reminder_on = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='joining_promises_recorded',
    )
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='joining_promises_closed',
    )
    closed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'employee_joining_promises'
        ordering = ['due_date', 'created_at']
        indexes = [models.Index(fields=['status', 'due_date'], name='join_promise_status_due_idx')]

    def __str__(self):
        return f'{self.get_kind_display()} due {self.due_date}'

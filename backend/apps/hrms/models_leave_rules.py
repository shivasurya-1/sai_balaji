"""Company leave and attendance rules that Head Office HR changes without code (Sai Balaji requirements section 4).

One row per installation (LeaveRuleSettings.current()). Every number the requirements call configurable lives here:
probation length, the emergency-leave cap, the monthly extra-CL slabs, when the leave year starts, the Sunday window
that counts as a full day, and how long biometric data is kept after someone leaves."""
import uuid
from datetime import time

from django.db import models


def default_extra_cl_slabs():
    # Requirements 4.3: present days out of 26 -> extra CL. 21-26 -> 2, 15-20 -> 1, below 15 -> 0.
    return [{'min_present': 21, 'max_present': 26, 'days': 2}, {'min_present': 15, 'max_present': 20, 'days': 1}]


class LeaveRuleSettings(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    probation_days = models.PositiveSmallIntegerField(
        default=200, help_text='Days from joining during which no paid leave is given; any absence is loss of pay.')
    emergency_leave_max_per_month = models.PositiveSmallIntegerField(
        default=2, help_text='Emergency leaves (taken from casual leave) allowed in a month. 0 turns emergency leave off.')
    extra_cl_enabled = models.BooleanField(default=True, help_text='Add casual leave each pay period based on present days.')
    extra_cl_base_days = models.PositiveSmallIntegerField(default=26, help_text='Present days are counted out of this many.')
    extra_cl_slabs = models.JSONField(default=default_extra_cl_slabs, help_text='[{min_present, max_present, days}]')
    leave_year_start_month = models.PositiveSmallIntegerField(
        default=1, help_text='Month the leave year starts: 1 = January (calendar year), 4 = April (financial year).')
    sunday_full_day_enabled = models.BooleanField(default=True)
    sunday_full_day_start = models.TimeField(default=time(9, 0))
    sunday_full_day_end = models.TimeField(default=time(13, 0))
    biometric_retention_days = models.PositiveSmallIntegerField(
        default=365, help_text='Days biometric data is kept after an employee leaves, then deleted.')
    auto_confirm_after_probation = models.BooleanField(
        default=True, help_text='Confirm employees automatically the day after probation ends (no manual confirmation).')
    worker_leave_unpaid = models.BooleanField(
        default=True, help_text='Every leave day a worker (worker employee ID) takes is loss of pay, whatever the leave type.')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hrms_leave_rule_settings'

    def __str__(self):
        return 'Leave and attendance rules'

    @classmethod
    def current(cls) -> 'LeaveRuleSettings':
        """The installation's rules (created with the requirement defaults the first time they are read)."""
        row = cls.objects.order_by('created_at').first()
        return row or cls.objects.create()


class ExtraLeaveCredit(models.Model):
    """One monthly extra-CL credit (or a zero-day check) per employee and pay period, so the job never credits twice."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='extra_leave_credits')
    period_start = models.DateField()
    period_end = models.DateField()
    present_days = models.DecimalField(max_digits=4, decimal_places=1)
    days_credited = models.DecimalField(max_digits=3, decimal_places=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'hrms_extra_leave_credits'
        ordering = ['-period_start']
        constraints = [models.UniqueConstraint(fields=['employee', 'period_start'], name='one_extra_cl_credit_per_period')]

    def __str__(self):
        return f'{self.employee_id} {self.period_start}: +{self.days_credited} CL'

"""Performance pay held back from a payslip and released in a later month.

Payroll holds PayrollSettings.performance_hold_percent of earned pay for employees whose salary record has
`performance_hold` on. When the cycle is marked paid, each held amount becomes one entry here; HR later releases an
employee's held entries, which adds them back as a payroll addition for the month HR picks."""
import uuid

from django.conf import settings
from django.db import models


class PerformanceHoldEntry(models.Model):
    STATUS_HELD = 'held'
    STATUS_RELEASED = 'released'
    STATUSES = (STATUS_HELD, STATUS_RELEASED)  # house rule: no new `choices=`; services set only these values

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='performance_holds')
    cycle = models.ForeignKey('payroll.PayrollCycle', on_delete=models.CASCADE, related_name='performance_holds')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, default=STATUS_HELD)
    released_adjustment = models.ForeignKey('payroll.PayrollAdjustment', on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='released_holds')
    released_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='performance_holds_released')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'payroll_performance_hold_entries'
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['employee', 'cycle'], name='one_performance_hold_per_cycle')]

    def __str__(self):
        return f'{self.employee_id} held {self.amount} ({self.status})'

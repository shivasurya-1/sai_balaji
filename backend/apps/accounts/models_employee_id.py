"""How employee IDs look (Settings > Employee ID). One row per installation.

Sai Balaji numbers people by category:
- Employee:  E + joining month + joining year (2 digits each) + sequence in that month, e.g. E1124002
- Worker:    W + joining month + joining year + sequence, e.g. W1124001
- Temporary: E- + running sequence that never resets, e.g. E-001

Each employment type belongs to one category (`type_categories`). The issuing rules live in services_employee_id."""
import uuid

from django.db import models

CATEGORY_EMPLOYEE = 'employee'
CATEGORY_WORKER = 'worker'
CATEGORY_TEMPORARY = 'temporary'
CATEGORY_CHOICES = [
    (CATEGORY_EMPLOYEE, 'Employee'),
    (CATEGORY_WORKER, 'Worker'),
    (CATEGORY_TEMPORARY, 'Temporary'),
]


def default_type_categories() -> dict:
    """Employment type -> ID category. A type left out is numbered as an employee."""
    return {'Worker': CATEGORY_WORKER, 'Temporary': CATEGORY_TEMPORARY}


class EmployeeIdScheme(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee_letter = models.CharField(max_length=3, default='E', help_text='Starts every employee ID, e.g. E in E1124002.')
    worker_letter = models.CharField(max_length=3, default='W', help_text='Starts every worker ID, e.g. W in W1124001.')
    temporary_prefix = models.CharField(max_length=5, default='E-', help_text='Starts every temporary ID, e.g. E- in E-001.')
    sequence_digits = models.PositiveSmallIntegerField(default=3, help_text='Digits of the monthly sequence (3: 001 to 999).')
    temporary_digits = models.PositiveSmallIntegerField(default=3, help_text='Digits of the temporary sequence (3: 001).')
    type_categories = models.JSONField(default=default_type_categories, blank=True,
                                       help_text='Employment type -> employee / worker / temporary.')
    updated_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accounts_employee_id_scheme'

    def __str__(self) -> str:
        return f'Employee ID format ({self.employee_letter} / {self.worker_letter} / {self.temporary_prefix})'

    @classmethod
    def current(cls) -> 'EmployeeIdScheme':
        """The installation's format, created with the Sai Balaji defaults the first time it is read."""
        row = cls.objects.order_by('created_at').first()
        return row or cls.objects.create()

    def category_for(self, employment_type: str) -> str:
        category = (self.type_categories or {}).get(employment_type or '')
        return category if category in dict(CATEGORY_CHOICES) else CATEGORY_EMPLOYEE


class EmployeeIdCounter(models.Model):
    """The last number handed out after one prefix (E1124, W0326, E- ...). Issuing takes max(this, highest number already
    used) + 1 and stores it, so a number is never handed out twice even before the employee record is saved."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    prefix = models.CharField(max_length=12, unique=True)
    last_number = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accounts_employee_id_counter'

    def __str__(self) -> str:
        return f'{self.prefix}: {self.last_number}'

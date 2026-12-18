"""Phase 7B Task F — loans and advances."""
import uuid

from django.db import models
from django.utils import timezone

from core.storage import AuthenticatedImageKitStorage


class LoanType(models.Model):
    INTEREST_NONE      = 'none'
    INTEREST_SIMPLE    = 'simple'
    INTEREST_REDUCING  = 'reducing'
    INTEREST_CHOICES = [
        (INTEREST_NONE, 'No interest'), (INTEREST_SIMPLE, 'Simple'), (INTEREST_REDUCING, 'Reducing balance'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    max_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    interest_type = models.CharField(max_length=20, choices=INTEREST_CHOICES, default=INTEREST_NONE)
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    max_tenure_months = models.PositiveSmallIntegerField(default=12)
    # Perquisite tax (interest below market rate is a taxable perquisite
    # under Indian tax law) — default OFF since no tax engine wiring exists
    # for it yet; flag exists so the data model doesn't need to change
    # later, stated plainly rather than silently computed.
    is_perquisite_taxable = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'payroll_loan_types_v2'
        ordering = ['code']

    def __str__(self):
        return self.code


class EmployeeLoan(models.Model):
    STATUS_ACTIVE     = 'active'
    STATUS_CLOSED     = 'closed'
    STATUS_FORECLOSED = 'foreclosed'
    STATUS_CHOICES = [
        (STATUS_ACTIVE, 'Active'), (STATUS_CLOSED, 'Closed'), (STATUS_FORECLOSED, 'Foreclosed'),
    ]
    # How the loan is paid back (client decision, 17 Dec 2026). 'flexible': no EMI and no schedule; Admin enters what is
    # recovered at each payroll run (services_loan_flexible), any amount up to the balance, or nothing. 'schedule': the
    # older fixed EMI plan. New loans are recorded as flexible; the column default keeps rows from before as schedule.
    MODE_SCHEDULE = 'schedule'
    MODE_FLEXIBLE = 'flexible'
    MODES = (MODE_SCHEDULE, MODE_FLEXIBLE)  # no `choices=` (house rule)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='loans')
    repayment_mode = models.CharField(max_length=10, default=MODE_SCHEDULE)
    loan_type = models.ForeignKey(LoanType, on_delete=models.PROTECT, related_name='loans')
    principal_amount = models.DecimalField(max_digits=12, decimal_places=2)
    tenure_months = models.PositiveSmallIntegerField()
    disbursement_date = models.DateField()
    outstanding_balance = models.DecimalField(max_digits=12, decimal_places=2)
    # A salary advance recovered at a fixed amount a month (the last instalment takes the remainder). Empty: the
    # principal is split evenly over tenure_months, as before.
    monthly_installment = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    # The interest agreed for THIS loan, copied when it is recorded, so editing the loan type later never changes it.
    # Empty only on rows built without terms: the loan type's interest applies (see `interest`).
    interest_type = models.CharField(max_length=20, null=True, blank=True)
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    # Flat interest is agreed once for the whole loan; postponing or paying early does not change it.
    total_interest = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    # When recovery starts. Empty: one month after the loan is given.
    first_due_date = models.DateField(null=True, blank=True)
    closed_on = models.DateField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    approved_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='loans_approved')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'payroll_employee_loans_v2'
        ordering = ['-disbursement_date']

    def __str__(self):
        return f'{self.employee_id} — {self.loan_type.code} ({self.principal_amount})'

    @property
    def is_flexible(self) -> bool:
        return self.repayment_mode == self.MODE_FLEXIBLE

    @property
    def interest(self) -> tuple:
        """(interest type, yearly rate) agreed for this loan."""
        if self.interest_type:
            return self.interest_type, self.interest_rate or 0
        return self.loan_type.interest_type, self.loan_type.interest_rate


class LoanEmiSchedule(models.Model):
    STATUS_PENDING  = 'pending'
    STATUS_DEDUCTED = 'deducted'
    STATUS_SKIPPED  = 'skipped'
    STATUS_DEFERRED = 'deferred'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'), (STATUS_DEDUCTED, 'Deducted'),
        (STATUS_SKIPPED, 'Skipped'), (STATUS_DEFERRED, 'Deferred'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    loan = models.ForeignKey(EmployeeLoan, on_delete=models.CASCADE, related_name='emi_schedule')
    installment_number = models.PositiveSmallIntegerField()
    due_date = models.DateField()
    principal_component = models.DecimalField(max_digits=12, decimal_places=2)
    interest_component = models.DecimalField(max_digits=12, decimal_places=2)
    emi_amount = models.DecimalField(max_digits=12, decimal_places=2)
    # Set when HR changes this month's deduction: what it was before, and why.
    original_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    change_note = models.CharField(max_length=255, blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    deducted_in_run = models.ForeignKey(
        'payroll.PayrollRun', on_delete=models.SET_NULL, null=True, blank=True, related_name='loan_emis_deducted',
    )
    # The payroll cycle whose payslip carries this instalment. Set when the cycle is processed (the row stays 'pending'),
    # turned into 'deducted' when the cycle is marked paid, and cleared again if the cycle is reprocessed or cancelled.
    deducted_in_cycle = models.ForeignKey(
        'payroll.PayrollCycle', on_delete=models.SET_NULL, null=True, blank=True, related_name='loan_emis',
    )

    class Meta:
        db_table = 'payroll_loan_emi_schedule_v2'
        unique_together = [('loan', 'installment_number')]
        ordering = ['loan', 'installment_number']

    def __str__(self):
        return f'{self.loan_id} EMI#{self.installment_number}'


def loan_proof_upload_path(instance, filename):
    extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else 'pdf'
    return f'loans/proofs/{instance.loan_id}/{timezone.now():%Y%m}/{uuid.uuid4().hex}.{extension}'


class LoanPayment(models.Model):
    """Money the employee paid back outside payroll (cash, bank transfer, UPI, cheque), with its proof when there is one. Never deleted: a
    wrong entry is voided with a reason and the balance is worked out again."""
    METHOD_CASH = 'cash'
    METHODS = {METHOD_CASH: 'Cash', 'bank_transfer': 'Bank transfer', 'upi': 'UPI', 'cheque': 'Cheque'}  # no `choices=` (house rule)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    loan = models.ForeignKey(EmployeeLoan, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    principal_component = models.DecimalField(max_digits=12, decimal_places=2)
    interest_component = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    interest_waived = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_on = models.DateField()
    method = models.CharField(max_length=20)
    reference_number = models.CharField(max_length=100, blank=True, default='')
    proof = models.FileField(upload_to=loan_proof_upload_path, storage=AuthenticatedImageKitStorage(), max_length=255, null=True, blank=True)
    proof_name = models.CharField(max_length=255, blank=True, default='')
    notes = models.CharField(max_length=255, blank=True, default='')
    is_closing = models.BooleanField(default=False, help_text='This payment settled and closed the loan.')
    recorded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    void_reason = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'payroll_loan_payments'
        ordering = ['paid_on', 'created_at']

    def __str__(self):
        return f'{self.loan_id} paid {self.amount} on {self.paid_on}'


class LoanRequest(models.Model):
    """An employee asks for a loan or salary advance (requirements 5: "Employee requests a loan or advance; Admin approves
    and sets the EMI"). Approving it creates the EmployeeLoan with the EMI Admin set; payroll then recovers it."""
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_CANCELLED = 'cancelled'
    STATUSES = (STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED, STATUS_CANCELLED)  # no `choices=` (house rule)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='loan_requests')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    requested_installment = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                                help_text='What the employee proposes to repay each month (optional).')
    reason = models.CharField(max_length=255)
    status = models.CharField(max_length=10, default=STATUS_PENDING)
    decided_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='loan_requests_decided')
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=255, blank=True, default='')
    loan = models.OneToOneField(EmployeeLoan, on_delete=models.SET_NULL, null=True, blank=True, related_name='request')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'payroll_loan_requests'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.employee_id} asks {self.amount} ({self.status})'

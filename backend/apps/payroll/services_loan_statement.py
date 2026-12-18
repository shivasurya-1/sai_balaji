"""A loan's totals and its transaction history, from what is recorded: the money given, payroll deductions, repayments outside
payroll, and months the employee did not pay. The screen, the Excel and the PDF statement all read this."""
from decimal import Decimal

from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanPayment
from apps.payroll.services_pay_periods import pay_month

ZERO = Decimal('0.00')
NO_MONEY = {'given': ZERO, 'paid': ZERO, 'principal': ZERO, 'interest': ZERO}


def pay_month_label(cycle) -> str:
    """'Dec 2026' for the payroll that pays December."""
    return f'{pay_month(cycle):%b %Y}' if cycle else ''


def _missed(row: LoanEmiSchedule) -> bool:
    # A foreclosed loan's leftover instalments are 'skipped' too, but nobody was asked to pay them.
    return row.status == LoanEmiSchedule.STATUS_DEFERRED or (row.status == LoanEmiSchedule.STATUS_SKIPPED and row.original_amount is not None)


def loan_totals(loan: EmployeeLoan) -> dict:
    """Principal and interest together: what is to be repaid in all, what is paid, and what is left."""
    rows, payments = list(loan.emi_schedule.all()), [p for p in loan.payments.all() if p.voided_at is None]
    deducted = [row for row in rows if row.status == LoanEmiSchedule.STATUS_DEDUCTED]
    is_active = loan.status == EmployeeLoan.STATUS_ACTIVE
    waiting = sorted((row for row in rows if is_active and row.status == LoanEmiSchedule.STATUS_PENDING),
                     key=lambda row: (row.due_date, row.installment_number))
    through_payroll = sum((row.emi_amount for row in deducted), ZERO)
    outside = sum((payment.amount for payment in payments), ZERO)
    left = sum((row.emi_amount for row in waiting), ZERO)
    interest = sum((row.interest_component for row in [*deducted, *waiting]), ZERO) + sum((p.interest_component for p in payments), ZERO)
    if loan.is_flexible:
        # No plan: what is left is the balance; recoveries entered on a payroll not paid yet are not counted as paid.
        left, waiting = (loan.outstanding_balance if is_active else ZERO), []
    return {
        'payable': through_payroll + outside + left, 'paid': through_payroll + outside, 'left': left, 'interest': interest,
        'paid_through_payroll': through_payroll, 'paid_outside': outside,
        'interest_waived': sum((payment.interest_waived for payment in payments), ZERO),
        'instalments_paid': len(deducted), 'instalments_left': len(waiting), 'months_missed': sum(_missed(row) for row in rows),
        'next_due_date': waiting[0].due_date.isoformat() if waiting else None,
        'next_amount': waiting[0].emi_amount if waiting else ZERO,
    }


def _deduction(row: LoanEmiSchedule) -> dict:
    cycle = row.deducted_in_cycle
    when = (cycle.paid_at.date() if cycle.paid_at else cycle.pay_date) if cycle else row.due_date
    is_changed = row.original_amount is not None and row.original_amount != row.emi_amount
    title = f'Payroll deduction, instalment {row.installment_number}'
    if row.loan.is_flexible:
        title = f'Recovered in payroll, {pay_month_label(cycle) or f"{row.due_date:%b %Y}"} pay'
    return {**NO_MONEY, 'id': str(row.id), 'date': when, 'kind': 'payroll', 'title': title,
            'detail': f'Changed from {row.original_amount}' + (f': {row.change_note}' if row.change_note else '') if is_changed else '',
            'paid': row.emi_amount, 'principal': row.principal_component, 'interest': row.interest_component}


def _missed_month(row: LoanEmiSchedule) -> dict:
    return {**NO_MONEY, 'id': str(row.id), 'date': row.due_date, 'kind': 'missed', 'title': f'Not paid, instalment {row.installment_number}',
            'detail': f'{row.original_amount or row.emi_amount} was due' + (f': {row.change_note}' if row.change_note else '')}


def _repayment(payment: LoanPayment) -> dict:
    parts = [LoanPayment.METHODS.get(payment.method, payment.method), payment.reference_number, payment.notes]
    if payment.interest_waived:
        parts.append(f'interest of {payment.interest_waived} waived')
    if payment.voided_at:
        parts.append(f'cancelled: {payment.void_reason}')
    return {**NO_MONEY, 'id': str(payment.id), 'date': payment.paid_on, 'kind': 'voided' if payment.voided_at else 'payment',
            'title': 'Paid in full, loan closed' if payment.is_closing else 'Repayment outside payroll', 'detail': ' · '.join(filter(None, parts)),
            'paid': payment.amount, 'principal': payment.principal_component, 'interest': payment.interest_component}


MONEY_KEYS = ('given', 'paid', 'principal', 'interest', 'balance')


def transactions_json(loan: EmployeeLoan) -> list[dict]:
    """loan_transactions() for an API answer: dates and amounts as text."""
    return [{**entry, 'date': entry['date'].isoformat(), **{key: str(entry[key]) for key in MONEY_KEYS}} for entry in loan_transactions(loan)]


def loan_transactions(loan: EmployeeLoan) -> list[dict]:
    """Oldest first, each with the principal still owed after it. A cancelled repayment is listed but changes nothing."""
    rows = list(loan.emi_schedule.all())
    entries = [_deduction(row) for row in rows if row.status == LoanEmiSchedule.STATUS_DEDUCTED]
    entries += [_missed_month(row) for row in rows if _missed(row)]
    entries += [_repayment(payment) for payment in loan.payments.all()]
    entries.sort(key=lambda entry: entry['date'])
    balance = Decimal(loan.principal_amount)
    for entry in entries:
        if entry['kind'] != 'voided':
            balance -= entry['principal']
        entry['balance'] = balance
    if loan.status == EmployeeLoan.STATUS_FORECLOSED and balance:
        entries.append({**NO_MONEY, 'id': f'{loan.id}-settled', 'date': loan.closed_on or loan.updated_at.date(), 'kind': 'settled',
                        'title': 'Closed early', 'detail': f'{balance} settled outside payroll, no payment recorded', 'balance': ZERO})
    given = {**NO_MONEY, 'id': str(loan.id), 'date': loan.disbursement_date, 'kind': 'given', 'title': 'Amount given to the employee',
             'detail': loan.notes, 'given': loan.principal_amount, 'balance': loan.principal_amount}
    return [given, *entries]

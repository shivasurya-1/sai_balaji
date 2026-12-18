"""The arithmetic of a loan's repayment schedule, in one place.

Everything that changes a running loan (a different amount this month, a missed month, a repayment outside payroll, a
voided entry) ends in rebuild_schedule(): the instalments still to come are worked out again from what was really paid,
so the schedule always adds up to the balance.

Interest:
- none:     instalments are principal only.
- simple:   flat. Agreed once for the whole loan (EmployeeLoan.total_interest); delays and early payments do not change it.
- reducing: each month's interest is charged on the principal still owed. Interest a short or missed month did not cover is
            carried to the next one (no interest on interest)."""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from dateutil.relativedelta import relativedelta
from django.utils import timezone

from apps.payroll.models import EmployeeLoan, LoanEmiSchedule, LoanType

ZERO = Decimal('0')
TWO_PLACES = Decimal('0.01')
MAX_INSTALMENTS = 360
TAIL = Decimal('1')   # a remainder of up to one rupee is added to the last instalment instead of a month of its own


class LoanRequestError(ValueError):
    """A loan action that breaks a rule; the message is shown to the user."""


def money(amount) -> Decimal:
    return Decimal(amount).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


@dataclass
class LoanState:
    """What is owed at one point of the schedule."""
    balance: Decimal            # principal
    flat_left: Decimal = ZERO   # simple interest: agreed interest not paid yet
    carry: Decimal = ZERO       # reducing: interest of earlier months not paid yet


def first_due(loan: EmployeeLoan) -> date:
    return loan.first_due_date or loan.disbursement_date + relativedelta(months=1)


def monthly_rate(loan: EmployeeLoan) -> Decimal:
    return Decimal(loan.interest[1]) / 100 / 12


def flat_interest_per_month(loan: EmployeeLoan) -> Decimal:
    return money(loan.principal_amount * monthly_rate(loan))


def interest_due(loan: EmployeeLoan, state: LoanState) -> Decimal:
    """Interest payable with the next instalment."""
    kind = loan.interest[0]
    if kind == LoanType.INTEREST_SIMPLE:
        return min(flat_interest_per_month(loan) + state.carry, state.flat_left)
    if kind == LoanType.INTEREST_REDUCING:
        return state.carry + money(state.balance * monthly_rate(loan))
    return ZERO


def total_left(loan: EmployeeLoan, state: LoanState) -> Decimal:
    """The most the next instalment can take: it would finish the loan."""
    if loan.interest[0] == LoanType.INTEREST_SIMPLE:
        return state.balance + state.flat_left
    return state.balance + interest_due(loan, state)


def split_instalment(loan: EmployeeLoan, state: LoanState, amount: Decimal) -> tuple[Decimal, Decimal]:
    """(principal, interest) of an instalment of `amount`: interest first, and never more than is owed."""
    left = total_left(loan, state)
    if amount >= left:
        return state.balance, left - state.balance
    interest = min(interest_due(loan, state), amount)
    principal = min(amount - interest, state.balance)
    return principal, amount - principal


def advance(loan: EmployeeLoan, state: LoanState, principal: Decimal, interest: Decimal) -> LoanState:
    """The state after an instalment that paid `principal` and `interest` (both 0 for a missed month)."""
    kind = loan.interest[0]
    carry = max(ZERO, interest_due(loan, state) - interest) if kind == LoanType.INTEREST_REDUCING else ZERO
    flat_left = max(ZERO, state.flat_left - interest) if kind == LoanType.INTEREST_SIMPLE else ZERO
    return LoanState(max(ZERO, state.balance - principal), flat_left, carry)


def instalment_rows(loan: EmployeeLoan, state: LoanState, instalment: Decimal) -> list[tuple[Decimal, Decimal]]:
    """(principal, interest) for every month still to come at `instalment` a month; the last one takes the remainder."""
    rows: list[tuple[Decimal, Decimal]] = []
    while total_left(loan, state) > 0:
        left = total_left(loan, state)
        if loan.interest[0] != LoanType.INTEREST_NONE and instalment < left and instalment <= interest_due(loan, LoanState(state.balance, state.flat_left)):
            raise LoanRequestError(f'The monthly amount must be more than the monthly interest ({interest_due(loan, LoanState(state.balance, state.flat_left))}).')
        amount = left if left - instalment <= TAIL else instalment
        principal, interest = split_instalment(loan, state, amount)
        rows.append((principal, interest))
        if amount >= left:
            return rows
        if len(rows) >= MAX_INSTALMENTS:
            raise LoanRequestError('The monthly amount is too small to ever repay this loan.')
        state = advance(loan, state, principal, interest)
    return rows


def opening_state(loan: EmployeeLoan) -> LoanState:
    return LoanState(Decimal(loan.principal_amount), Decimal(loan.total_interest or 0))


def _row_key(row: LoanEmiSchedule) -> tuple:
    return row.due_date, row.installment_number


def ensure_total_interest(loan: EmployeeLoan) -> None:
    """Loans recorded before total_interest existed: the flat interest is what their schedule adds up to."""
    if loan.interest[0] == LoanType.INTEREST_SIMPLE and loan.total_interest is None:
        rows = loan.emi_schedule.exclude(status__in=[LoanEmiSchedule.STATUS_SKIPPED, LoanEmiSchedule.STATUS_DEFERRED])
        loan.total_interest = sum((row.interest_component for row in rows), ZERO)
        loan.save(update_fields=['total_interest', 'updated_at'])


def state_after(loan: EmployeeLoan, rows) -> LoanState:
    """What is owed after these instalments (deducted, or already promised) and every repayment outside payroll."""
    ensure_total_interest(loan)
    state = opening_state(loan)
    payments = [p for p in loan.payments.all() if p.voided_at is None]

    def apply_payments(until: date | None):
        while payments and (until is None or payments[0].paid_on < until):
            paid = payments.pop(0)
            settled = paid.interest_component + paid.interest_waived
            state.balance = max(ZERO, state.balance - paid.principal_component)
            state.flat_left = max(ZERO, state.flat_left - settled)
            state.carry = max(ZERO, state.carry - settled)

    for row in sorted(rows, key=_row_key):
        apply_payments(row.due_date)
        is_paid = row.status in (LoanEmiSchedule.STATUS_PENDING, LoanEmiSchedule.STATUS_DEDUCTED)
        state = advance(loan, state, row.principal_component if is_paid else ZERO, row.interest_component if is_paid else ZERO)
    apply_payments(None)
    return state


def regular_instalment(loan: EmployeeLoan) -> Decimal:
    """The agreed monthly amount: set on the loan, or the first instalment of a loan agreed by number of months."""
    if loan.monthly_installment:
        return Decimal(loan.monthly_installment)
    first = loan.emi_schedule.order_by('installment_number').first()
    return Decimal(first.original_amount or first.emi_amount) if first else Decimal(loan.principal_amount)


def _month_index(anchor: date, day: date) -> int:
    return (day.year - anchor.year) * 12 + day.month - anchor.month


def rebuild_schedule(loan: EmployeeLoan, *, after: LoanEmiSchedule | None = None, instalment: Decimal | None = None) -> list[LoanEmiSchedule]:
    """Work out the instalments still to come again. Kept as they are: everything deducted or missed, instalments on a
    payroll cycle, and (with `after`) pending ones up to and including that row. A flexible loan has no plan to rebuild."""
    if loan.is_flexible:
        return []
    rows = list(LoanEmiSchedule.objects.select_for_update().filter(loan=loan))
    open_rows = [row for row in rows if row.status == LoanEmiSchedule.STATUS_PENDING and not row.deducted_in_cycle_id
                 and (after is None or (row.pk != after.pk and _row_key(row) > _row_key(after)))]
    open_ids = {row.pk for row in open_rows}
    kept = [row for row in rows if row.pk not in open_ids]
    plan = instalment_rows(loan, state_after(loan, kept), instalment or regular_instalment(loan))

    anchor = first_due(loan)
    last_kept = max((row.due_date for row in kept), default=None)
    if open_rows:
        start = _month_index(anchor, min(row.due_date for row in open_rows))
    else:
        # Nothing was waiting (a closed loan is opened again): start with the coming month, not with months gone by.
        start = max(_month_index(anchor, last_kept) + 1 if last_kept else 0, 0)
        while anchor + relativedelta(months=start) < timezone.localdate():
            start += 1
    LoanEmiSchedule.objects.filter(pk__in=open_ids).delete()
    number = max((row.installment_number for row in kept), default=0)
    return LoanEmiSchedule.objects.bulk_create([
        LoanEmiSchedule(loan=loan, installment_number=number + offset, due_date=anchor + relativedelta(months=start + offset - 1),
                        principal_component=principal, interest_component=interest, emi_amount=principal + interest)
        for offset, (principal, interest) in enumerate(plan, start=1)
    ])

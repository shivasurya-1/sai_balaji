"""Sai Balaji's two attendance periods (owner's rules, 17 Dec 2026).

Employees: each salary month's period is as many days long as the month being paid, and starts the day after the
previous period ended. That makes every period the pay month itself shifted back by a fixed number of days, set by one
known period: December 2026 pay covers 20 Nov - 20 Dec, an 11-day lead. So January pay is 21 Dec - 20 Jan, February 21 Jan
- 17 Feb (18 Feb in a leap year), March 18 Feb - 20 Mar. One day's pay is fixed / the days in the pay month.

Workers: the payroll run on the 10th pays the whole previous calendar month (1st to last day).
"""
import calendar
from datetime import date, timedelta

# December 2026 salary starts on 20 Nov 2026: periods start this many days before the 1st of the month being paid.
EMPLOYEE_PERIOD_LEAD_DAYS = 11
WORKER_PAY_DAY = 10


def employee_pay_period(pay_year: int, pay_month: int, lead_days: int = EMPLOYEE_PERIOD_LEAD_DAYS) -> tuple[date, date]:
    """(first, last) attendance day for an employee's salary of pay_month/pay_year."""
    first = date(pay_year, pay_month, 1)
    last = first.replace(day=calendar.monthrange(pay_year, pay_month)[1])
    shift = timedelta(days=lead_days)
    return first - shift, last - shift


def pay_month(cycle) -> date:
    """The month a payroll cycle pays (1st of that month): the month its period ends in. December pay runs 20 Nov - 20 Dec,
    so its adjustments, month-specific PT/LWF rules and financial year are December's, not November's."""
    return cycle.cycle_end.replace(day=1)


def financial_year_start(month: date) -> int:
    return month.year if month.month >= 4 else month.year - 1


def worker_pay_period(run_date: date) -> tuple[date, date]:
    """(first, last) attendance day for a worker payroll run on run_date: the whole previous calendar month."""
    last = run_date.replace(day=1) - timedelta(days=1)
    return last.replace(day=1), last

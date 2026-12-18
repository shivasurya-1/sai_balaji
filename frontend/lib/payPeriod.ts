/**
 * Back-to-back employee pay periods (mirror of backend apps/payroll/services_pay_periods.employee_pay_period):
 * each period is as long as the month being paid and starts `leadDays` before that month's 1st.
 * With 11: December pay = 20 Nov - 20 Dec, February = 21 Jan - 17 Feb.
 */
export interface PayPeriodDates {
  start: Date;
  end: Date;
}

/** month is 1-12. Dates are built at local midnight. */
export function shiftedPayPeriod(month: number, year: number, leadDays: number): PayPeriodDates {
  const start = new Date(year, month - 1, 1 - leadDays);
  const end = new Date(year, month, 0 - leadDays);   // day 0 of the next month = last day of this month
  return { start, end };
}

export function isoDate(value: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${value.getFullYear()}-${pad(value.getMonth() + 1)}-${pad(value.getDate())}`;
}

const SHORT_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "20 Nov – 20 Dec" */
export function periodLabel({ start, end }: PayPeriodDates): string {
  return `${start.getDate()} ${SHORT_MONTHS[start.getMonth()]} – ${end.getDate()} ${SHORT_MONTHS[end.getMonth()]}`;
}

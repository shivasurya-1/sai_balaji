// Promises made to a person at joining: the choices, the checks, and the dates. The server applies the same rules
// (services_joining_promises.py).

import { tr } from "@/lib/i18n/tr";
import type { PromiseEntry, PromiseKind } from "@/types/joiningPromise";

export const PROMISE_KINDS: { value: PromiseKind; label: string; icon: string; example: string }[] = [
  { value: "pay_rise",      label: "Pay rise",                icon: "ti-trending-up",    example: "e.g. Salary to be raised to 30,000 a month" },
  { value: "work_location", label: "Change of work location", icon: "ti-map-pin",        example: "e.g. Move to the Hyderabad office" },
  { value: "promotion",     label: "Promotion or new role",   icon: "ti-stairs-up",      example: "e.g. To be made Site Supervisor" },
  { value: "other",         label: "Other promise",           icon: "ti-message-circle", example: "e.g. Accommodation to be arranged" },
];

export const MIN_PROMISE_MONTHS = 1;
export const MAX_PROMISE_MONTHS = 60;
export const MAX_PROMISE_LENGTH = 300;

/** The list HR works from; the reminder notice opens it too. */
export const PROMISES_DUE_PATH = "/dashboard/employees?promises=due";

export const emptyPromise = (id: string): PromiseEntry => ({ id, kind: "", details: "", months: "" });

/** An untouched card is not a promise: it is left out instead of blocking the hire. */
export const isPromiseStarted = (entry: PromiseEntry): boolean => Boolean(entry.kind || entry.details.trim() || entry.months.trim());

export function areMonthsValid(months: string): boolean {
  const count = Number(months);
  return /^\d{1,2}$/.test(months.trim()) && count >= MIN_PROMISE_MONTHS && count <= MAX_PROMISE_MONTHS;
}

/** What is still missing on one promise, or null. */
export function promiseProblem(entry: PromiseEntry): string | null {
  if (!entry.kind) return tr("Choose what kind of promise it is.");
  if (!entry.details.trim()) return tr("Write what was promised.");
  if (!areMonthsValid(entry.months)) return tr("Enter after how many months it is due, from {from} to {to}.", { from: MIN_PROMISE_MONTHS, to: MAX_PROMISE_MONTHS });
  return null;
}

/** The first thing to correct in the list, saying which promise it is in when there are several. */
export function promisesProblem(entries: PromiseEntry[]): string | null {
  for (const [index, entry] of entries.entries()) {
    const problem = isPromiseStarted(entry) ? promiseProblem(entry) : null;
    if (problem) return entries.length > 1 ? `${tr("Promise {number}", { number: index + 1 })}: ${problem}` : problem;
  }
  return null;
}

/** Joining date plus months as ISO "YYYY-MM-DD", or "" while either is missing. 31 August + 6 months is 28 February. */
export function promiseDueDate(joinedOn: string, months: string): string {
  const parts = /^(\d{4})-(\d{2})-(\d{2})/.exec(joinedOn);
  if (!parts || !areMonthsValid(months)) return "";
  const monthIndex = Number(parts[2]) - 1 + Number(months);
  const year = Number(parts[1]) + Math.floor(monthIndex / 12);
  const month = monthIndex % 12;
  const lastDay = new Date(year, month + 1, 0).getDate();
  return [year, String(month + 1).padStart(2, "0"), String(Math.min(Number(parts[3]), lastDay)).padStart(2, "0")].join("-");
}

/** "Due in 8 days", "Due today", "3 days overdue". */
export function dueText(daysLeft: number): string {
  if (daysLeft === 0) return tr("Due today");
  if (daysLeft === 1) return tr("Due tomorrow");
  if (daysLeft > 1) return tr("Due in {count} days", { count: daysLeft });
  return daysLeft === -1 ? tr("1 day overdue") : tr("{count} days overdue", { count: -daysLeft });
}

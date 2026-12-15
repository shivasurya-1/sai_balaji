import type { LoanInterestType } from "@/types/loans";

export interface PreviewEmiRow {
  installmentNumber: number;
  dueDate: string;
  principal: number;
  interest: number;
  total: number;
  balanceAfter: number;
}

export interface LoanSchedulePreview {
  rows: PreviewEmiRow[];
  tenureMonths: number;
  totalPrincipal: number;
  totalInterest: number;
  totalPayable: number;
  firstDueDate: string;
  lastDueDate: string;
}

function round2(value: number): number {
  return Math.round((value + Number.EPSILON) * 100) / 100;
}

/** Add months to YYYY-MM-DD clamping day to end of target month (mirrors dateutil.relativedelta). */
export function addMonthsIso(isoDate: string, months: number): string {
  const parts = isoDate.split("-").map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) return "";
  const [year, month, day] = parts;
  const totalMonths = (year * 12 + (month - 1)) + months;
  const targetYear = Math.floor(totalMonths / 12);
  const targetMonthIndex = ((totalMonths % 12) + 12) % 12;
  const maxDay = new Date(Date.UTC(targetYear, targetMonthIndex + 1, 0)).getUTCDate();
  const clampedDay = Math.min(day, maxDay);
  const mm = String(targetMonthIndex + 1).padStart(2, "0");
  const dd = String(clampedDay).padStart(2, "0");
  return `${targetYear}-${mm}-${dd}`;
}

function equalPrincipalRows(principal: number, tenureMonths: number): number[] {
  const base = round2(principal / tenureMonths);
  const rows = Array.from({ length: tenureMonths }, () => base);
  const remainder = round2(principal - base * tenureMonths);
  rows[rows.length - 1] = round2(rows[rows.length - 1] + remainder);
  return rows;
}

const MAX_MONTHS = 360;

/** A fixed amount a month until everything is repaid, interest first (mirrors services_loan_schedule.instalment_rows).
 *  A remainder of up to one rupee joins the last month. Null when the amount never gets past the interest. */
function fixedInstallmentRows(principal: number, installment: number, interestType: LoanInterestType, annualRate: number): Array<[number, number]> | null {
  const monthlyRate = interestType === "none" ? 0 : annualRate / 1200;
  const flatMonthly = interestType === "simple" ? round2(principal * monthlyRate) : 0;
  if (installment <= round2(principal * monthlyRate)) return null;
  let flatLeft = interestType === "simple" ? round2(flatMonthly * Math.ceil(round2(principal / (installment - flatMonthly) * 1e6) / 1e6)) : 0;
  const rows: Array<[number, number]> = [];
  let balance = round2(principal);
  while (rows.length < MAX_MONTHS) {
    const interest = interestType === "simple" ? Math.min(flatMonthly, flatLeft) : round2(balance * monthlyRate);
    const left = round2(balance + (interestType === "simple" ? flatLeft : interest));
    if (left - installment <= 1) {
      rows.push([balance, round2(left - balance)]);
      return rows;
    }
    const principalPart = Math.min(round2(installment - interest), balance);
    rows.push([principalPart, round2(installment - principalPart)]);
    flatLeft = round2(flatLeft - (installment - principalPart));
    balance = round2(balance - principalPart);
  }
  return null;
}

function buildInterestRows(
  principal: number,
  interestType: LoanInterestType,
  annualRate: number,
  tenureMonths: number,
  monthlyInstallment: number | null,
): Array<[number, number]> | null {
  if (monthlyInstallment && monthlyInstallment > 0) return fixedInstallmentRows(principal, monthlyInstallment, interestType, annualRate);
  if (interestType === "none" || annualRate <= 0) {
    return equalPrincipalRows(principal, tenureMonths).map(p => [p, 0]);
  }
  if (interestType === "simple") {
    const totalInterest = round2((principal * annualRate / 100) * (tenureMonths / 12));
    const principalRows = equalPrincipalRows(principal, tenureMonths);
    const interestPerMonth = round2(totalInterest / tenureMonths);
    const pairs: Array<[number, number]> = principalRows.slice(0, -1).map(p => [p, interestPerMonth]);
    const lastInterest = round2(totalInterest - interestPerMonth * (tenureMonths - 1));
    pairs.push([principalRows[principalRows.length - 1], lastInterest]);
    return pairs;
  }
  const monthlyRate = annualRate / 100 / 12;
  const factor = Math.pow(1 + monthlyRate, tenureMonths);
  const emi = round2((principal * monthlyRate * factor) / (factor - 1));
  const pairs: Array<[number, number]> = [];
  let balance = principal;
  for (let month = 1; month <= tenureMonths; month += 1) {
    const interest = round2(balance * monthlyRate);
    const principalPart = month === tenureMonths ? round2(balance) : round2(emi - interest);
    balance = round2(balance - principalPart);
    pairs.push([principalPart, interest]);
  }
  return pairs;
}

/** Client-side EMI schedule preview matching backend services_loans.generate_emi_schedule. */
export function buildLoanSchedulePreview(params: {
  principal: number;
  disbursementDate: string;
  interestType: LoanInterestType;
  annualRate: number;
  monthlyInstallment: number | null;
  tenureMonths: number | null;
  /** First deduction; empty means one month after the loan is given. */
  firstDueDate?: string | null;
}): LoanSchedulePreview | null {
  const { principal, disbursementDate, interestType, annualRate, monthlyInstallment, tenureMonths } = params;
  if (!(principal > 0) || !disbursementDate) return null;

  if (interestType !== "none" && !(annualRate > 0)) return null;
  const hasInstallment = monthlyInstallment !== null && monthlyInstallment > 0;
  const months = tenureMonths ?? 0;
  if (!hasInstallment && (!(months >= 1) || months > MAX_MONTHS)) return null;

  const pairs = buildInterestRows(principal, interestType, annualRate, months, monthlyInstallment);
  if (!pairs) return null;
  const firstDue = params.firstDueDate || addMonthsIso(disbursementDate, 1);
  let runningBalance = round2(principal);
  let totalInterest = 0;

  const rows: PreviewEmiRow[] = pairs.map(([p, i], index) => {
    runningBalance = Math.max(0, round2(runningBalance - p));
    totalInterest = round2(totalInterest + i);
    return {
      installmentNumber: index + 1,
      dueDate: addMonthsIso(firstDue, index),
      principal: p,
      interest: i,
      total: round2(p + i),
      balanceAfter: runningBalance,
    };
  });

  return {
    rows,
    tenureMonths: rows.length,
    totalPrincipal: round2(principal),
    totalInterest,
    totalPayable: round2(principal + totalInterest),
    firstDueDate: rows[0]?.dueDate ?? "",
    lastDueDate: rows[rows.length - 1]?.dueDate ?? "",
  };
}

export function formatRupees(value: string | number): string {
  const numeric = Number(value);
  if (Number.isNaN(numeric)) return "0.00";
  return numeric.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

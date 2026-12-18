import { tr } from "@/lib/i18n/tr";
import type { EsiMode, PfMode, SalaryFieldValues, SalaryPreviewContext, SalarySetupRecord } from "@/types/salarySetup";

// Salary is entered as a MONTHLY CTC (Sai Balaji). It is stored as annual = monthly x 12; annual is only ever shown,
// read-only, as monthly x 12.

export const EMPTY_SALARY_FIELDS: SalaryFieldValues = {
  monthlyCtc: "", salaryStructure: "", pfMode: "branch", esiMode: "state", performanceHold: false,
};

/** "180000.00" -> "15000"; blank/invalid -> "". */
export function monthlyFromAnnual(annual: string | number | null | undefined): string {
  const amount = Number(annual);
  return annual === null || annual === undefined || annual === "" || !Number.isFinite(amount) || amount <= 0
    ? "" : String(Math.round(amount / 12));
}

/** The typed monthly CTC as a number, or null when blank / not a positive number. */
export function parseMonthlyCtc(text: string): number | null {
  if (text.trim() === "") return null;
  const amount = Number(text);
  return Number.isFinite(amount) && amount > 0 ? amount : null;
}

/** "15000" -> 180000 (0 when blank or invalid). */
export function annualFromMonthly(text: string): number {
  const amount = parseMonthlyCtc(text);
  return amount === null ? 0 : Math.round(amount * 12 * 100) / 100;
}

/** Why the monthly CTC cannot be saved, or null. A blank one is only an error when `isRequired`. */
export function monthlyCtcError(text: string, isRequired: boolean): string | null {
  if (text.trim() === "") return isRequired ? tr("Enter the monthly CTC.") : null;
  return parseMonthlyCtc(text) === null ? tr("Monthly CTC must be a number greater than 0.") : null;
}

/** Start the fields from the salary record in force (or the defaults when there is none). */
export function salaryFieldsFromRecord(
  record: Pick<SalarySetupRecord, "annual_ctc" | "salary_structure" | "pf_mode" | "esi_mode" | "performance_hold"> | null,
): SalaryFieldValues {
  if (!record) return EMPTY_SALARY_FIELDS;
  return {
    monthlyCtc: monthlyFromAnnual(record.annual_ctc),
    salaryStructure: record.salary_structure ?? "",
    pfMode: record.pf_mode ?? "branch",
    esiMode: record.esi_mode ?? "state",
    performanceHold: record.performance_hold ?? false,
  };
}

/** The salary part of a save to /payroll/employee-salary/ (the server converts monthly_ctc to annual). */
export function salarySavePayload(values: SalaryFieldValues): {
  monthly_ctc: string; salary_structure: string | null; pf_mode: PfMode; esi_mode: SalaryFieldValues["esiMode"]; performance_hold: boolean;
} {
  return {
    monthly_ctc: values.monthlyCtc.trim(), salary_structure: values.salaryStructure || null,
    pf_mode: values.pfMode, esi_mode: values.esiMode, performance_hold: values.performanceHold,
  };
}

/** Body for POST /payroll/salary-preview/, or null while there is no valid monthly CTC to preview. */
export function salaryPreviewBody(values: SalaryFieldValues, context: SalaryPreviewContext): Record<string, string | boolean> | null {
  if (parseMonthlyCtc(values.monthlyCtc) === null) return null;
  const body: Record<string, string | boolean> = {
    monthly_ctc: values.monthlyCtc.trim(), pf_mode: values.pfMode, esi_mode: values.esiMode, performance_hold: values.performanceHold,
  };
  if (values.salaryStructure) body.salary_structure = values.salaryStructure;
  if (context.employee) body.employee = context.employee;
  if (context.branchName) body.branch_name = context.branchName;
  if (context.employmentType) body.employment_type = context.employmentType;
  return body;
}

/** "₹13,581" — whole rupees, Indian grouping. */
export function rupees(amount: number | string): string {
  return `₹${Math.round(Number(amount) || 0).toLocaleString("en-IN")}`;
}

/** The salary keys the Hire wizard / Edit record keep in their employment draft (snake_case, as saved in draft_data). */
export interface SalaryDraftKeys {
  monthly_ctc: string;
  salary_structure: string;
  pf_mode: PfMode;
  esi_mode: EsiMode;
}

export function salaryFieldsFromDraft(draft: SalaryDraftKeys): SalaryFieldValues {
  return {
    monthlyCtc: draft.monthly_ctc, salaryStructure: draft.salary_structure,
    pfMode: draft.pf_mode, esiMode: draft.esi_mode, performanceHold: false,
  };
}

export function salaryDraftFromFields(fields: SalaryFieldValues): SalaryDraftKeys {
  return { monthly_ctc: fields.monthlyCtc, salary_structure: fields.salaryStructure, pf_mode: fields.pfMode, esi_mode: fields.esiMode };
}

/** A saved hire draft: monthly_ctc, or (drafts saved before monthly CTC) annual_ctc / 12. */
export function monthlyCtcFromSavedDraft(draft: Record<string, unknown>): string {
  const monthly = draft.monthly_ctc;
  if (typeof monthly === "string" || typeof monthly === "number") return String(monthly);
  const annual = draft.annual_ctc;
  return typeof annual === "string" || typeof annual === "number" ? monthlyFromAnnual(annual) : "";
}

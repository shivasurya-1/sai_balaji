// Salary Setup (Payroll > Salary Setup): employees together with their salary record, and the counts shown in the KPI
// cards. Both come from the server, which uses the same "payroll ready" definition as the dashboards.

export type SalarySetupState = "configured" | "scheduled" | "missing";
export type SalarySetupFilter = "all" | "configured" | "missing" | "ready" | "blocked";

export interface SalarySetupRecord {
  id: string;
  annual_ctc: string;
  monthly_ctc: string;
  effective_from: string;
  salary_structure: string | null;
  structure_name: string | null;
  reason_note: string;
  pf_mode: PfMode;
  esi_mode: EsiMode;
  performance_hold: boolean;
}

/** How PF is worked out for one employee: follow the branch, capped at the ceiling, employee or both shares on actual wage, or none. */
export type PfMode = "branch" | "capped" | "employee_actual" | "both_actual" | "not_applicable";
export type EsiMode = "state" | "not_applicable";

export interface SalarySetupRow {
  uuid: string;
  employee_id: string;
  full_name: string;
  department: string;
  branch: string;
  salary: SalarySetupRecord | null;
  /** configured: a current record; scheduled: a record that starts in the future; missing: none. */
  state: SalarySetupState;
  payroll_ready: boolean;
  /** Why this employee is not payroll ready (empty when ready). */
  blockers: string[];
}

export interface SalarySetupPage {
  count: number;
  page: number;
  page_size: number;
  total_pages: number;
  results: SalarySetupRow[];
}

export interface SalarySetupSummary {
  total: number;
  configured: number;
  scheduled: number;
  missing: number;
  payroll_ready: number;
  blocked: number;
  blocked_by: { no_salary_record: number; no_salary_structure: number; no_bank_details: number };
  /** What "payroll ready" requires, in plain words. */
  requirements: string[];
}

/** The salary inputs captured everywhere (Salary Setup, Basic pay, Hire wizard). Salary is entered as a MONTHLY CTC. */
export interface SalaryFieldValues {
  monthlyCtc: string;
  /** "" = use the employee's designation / branch / company default structure. */
  salaryStructure: string;
  pfMode: PfMode;
  esiMode: EsiMode;
  performanceHold: boolean;
}

/** POST /payroll/salary-preview/: one full month (no loss of pay) from the real payroll engine. Income tax not included. */
export interface SalaryPreview {
  monthly_ctc: number;
  annual_ctc: number;
  salary_structure: string;
  structure_name: string;
  gross: number;
  basic: number;
  components: { name: string; amount: number }[];
  employer_pf: number;
  employer_esi: number;
  employee_pf: number;
  employee_esi: number;
  pt: number;
  lwf: number;
  other_deductions: Record<string, number>;
  total_deductions: number;
  net_pay: number;
}

/** Who/where the preview is for, so branch PF settings, state ESI/PT and the default structure resolve as payroll does. */
export interface SalaryPreviewContext {
  employee?: string;
  branchName?: string;
  employmentType?: string;
}

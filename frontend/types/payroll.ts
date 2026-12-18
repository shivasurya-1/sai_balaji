export type PayDayBasis = "calendar_days" | "working_days";
export type RoundingMode = "none" | "nearest" | "up";

export interface PayrollSettings {
  id: string;
  cycle_start_day: number;
  cycle_end_day: number;
  pay_day: number;
  approval_levels: "HR" | "L1" | "L1_L2";
  employee_query_window_hours: number;
  default_working_days_per_month: number;
  pay_day_basis: PayDayBasis;
  /** Back-to-back periods: days before the pay month's 1st that its period starts (null = start/end day fields). */
  period_lead_days: number | null;
  statutory_on_earned_pay: boolean;
  deduct_income_tax: boolean;
  pf_default_rate: string;
  pf_default_wage_ceiling: string;
  performance_hold_percent: string;
  contribution_rounding: RoundingMode;
  net_pay_rounding: RoundingMode;
  payslip_access: "direct" | "on_request";
  enable_reimbursements: boolean;
  enable_bonuses: boolean;
  basic_pay_visible_lines: string[];
  eps_rate: string;
  eps_wage_ceiling: string | null;
  eps_age_limit: number;
  edli_rate: string;
  edli_wage_ceiling: string;
  epf_admin_rate: string;
  epf_admin_min_amount: string;
  created_at: string;
  updated_at: string;
}

export interface SalaryComponent {
  id: string;
  code: string;
  name: string;
  component_type: "earning" | "deduction" | "allowance";
  calculation_type:
    | "percentage_of_ctc"
    | "percentage_of_basic"
    | "percentage_of_basic_plus_da"
    | "fixed"
    | "balance_to_ctc"
    | "metro_hra_of_basic";
  value: string;
  is_taxable: boolean;
  is_active: boolean;
  order: number;
  effective_from: string;
  reset_override: boolean;
  affected_employee_count: number;
  created_at: string;
  updated_at: string;
}

export interface CompanyAllowance {
  id: string;
  code: string;
  name: string;
  payslip_label: string;
  is_taxable: boolean;
  is_active: boolean;
  display_order: number;
  created_at: string;
  updated_at: string;
}

export interface SalaryStructure {
  id: string;
  name: string;
  description: string;
  is_default: boolean;
  is_active: boolean;
  ctc_includes_employer_pf: boolean;
  employer_esi_in_ctc: boolean;
  designations: string[];
  components: SalaryComponent[];
  created_at: string;
  updated_at: string;
}

export interface SalaryStructureListItem {
  id: string;
  name: string;
  description: string;
  is_default: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface PTSlabItem {
  min: number;
  max: number | null;
  amount: number;
  gender?: "all" | "male" | "female";
  month_overrides?: Record<string, number>;
}

export interface PtStatePreset {
  state_code: string;
  aliases: string[];
  state_name: string;
  pt_applicable: boolean;
  citation: string;
  note: string;
  pt_slabs: PTSlabItem[];
}

export interface StatutoryRevisionEntry {
  effective_from: string | null;
  effective_to: string | null;
  source_citation: string;
  change_note: string;
  verified_on: string | null;
  verified_by_name: string;
  schemes: Record<string, Record<string, unknown>>;
}

export interface StatutoryConfig {
  id: string;
  state: string;
  state_name: string;
  state_code: string;
  pt_applicable: boolean;
  pt_slabs: PTSlabItem[];
  esi_applicable: boolean;
  esi_wage_ceiling: string;
  esi_pwd_wage_ceiling: string | null;
  esi_employee_rate: string;
  esi_employer_rate: string;
  esi_daily_wage_exemption_threshold: string;
  lwf_applicable: boolean;
  lwf_employee_amount: string;
  lwf_employer_amount: string;
  lwf_frequency: "monthly" | "halfyearly" | "annual";
  lwf_due_months: number[];
  created_at: string;
  updated_at: string;
}

export interface BranchPayrollConfig {
  id: string;
  branch: string;
  branch_name: string;
  branch_state: string;
  salary_structure: string | null;
  structure_name: string | null;
  resolved_salary_structure: string | null;
  pf_applicable: boolean;
  pf_employee_rate: string;
  pf_employer_rate: string;
  pf_wage_ceiling: string;
  pf_wage_basis: "basic_only" | "basic_plus_allowances";
  created_at: string;
  updated_at: string;
}

export type CtcRevisionReason = "initial" | "promotion" | "increment" | "market_correction" | "correction" | "other";

export interface EmployeeSalaryConfig {
  id: string;
  employee: string;
  employee_name: string;
  employee_id_code: string;
  annual_ctc: string;
  monthly_ctc: string;
  salary_structure: string | null;
  /** The structure actually used for this record — the assigned one, else the branch or company default. */
  resolved_salary_structure: string | null;
  structure_name: string | null;
  effective_from: string;
  reason: CtcRevisionReason | "";
  reason_display: string;
  reason_note: string;
  // The specific PromotionRecord (if any) this CTC revision was for — see
  // EmployeeSalaryConfig.linked_promotion's own docstring for why this
  // exists (dates alone can't reliably say "this raise was for that
  // promotion").
  linked_promotion: string | null;
  linked_promotion_designation: string | null;
  linked_promotion_effective_date: string | null;
  // Pay-scale details HR records with the CTC (the Basic pay dialog). The monthly breakup is derived
  // from annual_ctc + these; only deliberate overrides are stored.
  pay_scale_group: string;
  pay_scale_level: string;
  basic_percent: number;
  earnings_override: Record<string, number>;
  /** The employee's own tax-regime election (read-only here). */
  employee_tax_regime: "old" | "new" | "";
  pf_mode: "branch" | "capped" | "employee_actual" | "both_actual" | "not_applicable";
  esi_mode: "state" | "not_applicable";
  performance_hold: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProcessPayrollResult {
  payslip_count: number;
  skipped: string[];
}

export interface EligibleEmployee {
  id: string;
  employee_id: string;
  full_name: string;
  department: string;
  designation: string;
}

export interface PayrollCycle {
  id: string;
  cycle_start: string;
  cycle_end: string;
  pay_date: string;
  status: string;
  branch: string | null;
  branch_name: string | null;
  created_by: string;
  created_by_name: string;
  l1_approver_name: string | null;
  l2_approver_name: string | null;
  attendance_l1_approved_at: string | null;
  attendance_l2_approved_at: string | null;
  query_window_closes_at: string | null;
  paid_at: string | null;
  cancelled_at: string | null;
  cancelled_by: string | null;
  cancelled_by_name: string | null;
  cancellation_reason: string;
  notes: string;
  payslip_count: number;
  created_at: string;
  updated_at: string;
}

export interface ManagerApproval {
  id: string;
  cycle: string;
  manager: string;
  manager_name: string;
  manager_email: string;
  approved_at: string | null;
  self_approved_at: string | null;
  note: string;
  created_at: string;
  updated_at: string;
}

export interface ManagerApprovalStatus {
  approvals: ManagerApproval[];
  approved_count: number;
  total_count: number;
  all_approved: boolean;
  current_user_pending: boolean;
}

export interface EmployeePayslip {
  id: string;
  cycle: string;
  cycle_start: string;
  cycle_end: string;
  pay_date: string;
  employee: string;
  employee_name: string;
  employee_id_code: string;
  department: string;
  branch: string;
  salary_structure: string | null;
  structure_name: string | null;
  annual_ctc: string;
  monthly_ctc: string;
  basic: string;
  hra: string;
  special_allowance: string;
  other_earnings: Record<string, number>;
  /** Named deductions besides the statutory ones (loan recovery, performance hold, rounding off). */
  other_deductions?: Record<string, number>;
  reimbursements: string;
  bonus: string;
  bonus_breakdown: BonusEntry[];
  gross_earnings: string;
  income_tax?: string;
  adjustments_earning?: string;
  adjustments_deduction?: string;
  total_working_days: number;
  lop_days: string;
  lop_deduction: string;
  pf_employee: string;
  pf_employer: string;
  esi_employee: string;
  esi_employer: string;
  pt_deduction: string;
  lwf_employee: string;
  lwf_employer: string;
  total_deductions: string;
  net_pay: string;
  status: "draft" | "sent" | "acknowledged" | "queried" | "resolved" | "paid";
  payslip_pdf: string | null;
  sent_at: string | null;
  query_deadline: string | null;
  paid_at: string | null;
  open_query_count: number;
  created_at: string;
  updated_at: string;
}

export interface PayslipQuery {
  id: string;
  payslip: string;
  raised_by: string;
  raised_by_name: string;
  description: string;
  status: "open" | "resolved";
  resolved_by: string | null;
  resolved_by_name: string | null;
  resolution_note: string;
  created_at: string;
  updated_at: string;
}

export interface BonusEntry {
  type: string;
  amount: string;
  note: string;
}

export interface ExpenseItem {
  id: string;
  title: string;
  category: string;
  amount: string;
  expense_date: string;
  already_included: boolean;
}

export interface EmployeeExpenseSummary {
  payslip_id: string;
  employee_id: string;
  employee_name: string;
  employee_code: string;
  current_reimbursements: string;
  expenses: ExpenseItem[];
}

export interface ReferralBonusItem {
  id: string;
  bonus_amount: string;
  candidate_name: string;
}

export interface EmployeeReferralSummary {
  payslip_id: string;
  employee_id: string;
  employee_name: string;
  employee_code: string;
  referral_bonuses: ReferralBonusItem[];
}

export interface EcrChallanSummary {
  member_count: number;
  total_epf_wages: number;
  total_edli_wages: number;
  account_1_employee_epf: number;
  account_1_employer_epf: number;
  account_1_total: number;
  account_2_admin: number;
  account_10_eps: number;
  account_21_edli: number;
  account_22_edli_admin: number;
  grand_total: number;
}

export interface EcrValidationIssue {
  employee_code: string;
  employee_name: string;
  issue: string;
}

export interface EcrValidationReport {
  ready_to_file: boolean;
  employee_count: number;
  ready_count: number;
  blocking_issues: EcrValidationIssue[];
  warnings: EcrValidationIssue[];
  challan_summary: EcrChallanSummary;
}

export interface TaxSlabRow {
  start: string;
  end: string | null;
  rate: string;
}

export interface SurchargeSlabRow {
  min: string;
  max: string | null;
  rate: string;
}

export interface TaxYearConfigItem {
  id: string;
  regime: string;
  regime_code: "new" | "old";
  regime_name: string;
  financial_year_start: number;
  financial_year_label: string;
  slabs: TaxSlabRow[];
  rebate_threshold: string;
  standard_deduction: string;
  cess_rate: string;
  surcharge_slabs: SurchargeSlabRow[];
  source_citation: string;
  is_default: boolean;
  updated_by_name: string;
  created_at: string;
  updated_at: string;
}

export interface TaxSectionItem {
  id: string;
  code: string;
  name: string;
  applicable_regime_codes: string[];
  cap_amount: string | null;
  is_active: boolean;
}

export interface TaxConfigPayload {
  financial_years: number[];
  configs: TaxYearConfigItem[];
  sections: TaxSectionItem[];
}

export interface TaxPreviewResult {
  annual_gross: string;
  old_regime_deductions: string;
  annual_tax: string;
  monthly_tds: string;
  effective_rate_pct: string;
}

// ── Attendance approval screen (payroll attendance-summary / attendance-daily) ──
// Shared by Approvals → Attendance Approval and the payroll run's Approval step ("HR only" mode).

/** One employee row of a cycle's attendance summary. The payroll fields come from the salary engine's own rules. */
export interface AttendanceSummaryEmployee {
  employee_id: string;
  employee_uuid: string;
  full_name: string;
  department: string;
  designation: string;
  present_days: number;
  late_days: number;
  half_days: number;
  absent_days: number;
  on_leave_days: number;
  /** Loss-of-pay days exactly as the payslip counts them (absent + ½ half days + late-mark LOP + unpaid leave). */
  lop_days: number;
  working_hours: number;
  in_payroll?: boolean;
  pay_days?: number;
  late_lop?: number;
  leave_lop?: number;
  paid_days?: number;
}

export interface CycleAttendanceSummary {
  cycle: {
    id: string;
    cycle_start: string;
    cycle_end: string;
    pay_date: string;
    status: string;
    l1_approver: string | null;
    l2_approver: string | null;
    l1_approved_at: string | null;
    l2_approved_at: string | null;
    hr_self_approved_at: string | null;
    manager_approvals: ManagerApproval[];
    mgr_approved_count: number;
    mgr_total_count: number;
    mgr_all_approved: boolean;
    current_user_pending: boolean;
    /** "HR" when no manager signs off (Admin / HR reviews and submits in the run), else null. */
    approval_levels: "HR" | null;
    is_submitted: boolean;
    /** Admin / HR may still change days from the run (HR-only mode, not yet submitted). */
    can_edit_days: boolean;
    submitted_by: string | null;
    submitted_at: string | null;
  };
  employees: AttendanceSummaryEmployee[];
}

export interface AttendanceDailyDay {
  date: string;
  day: string;
  status: string;
  status_label: string;
  working_hours: number;
  is_flagged: boolean;
  record_id: string | null;
  clock_in: string;
  clock_out: string;
  note: string;
  leave: { type: string; is_unpaid: boolean } | null;
  hr_changed: boolean;
  /** Inside the employee's employed window of the period (only these days count for pay). */
  in_window: boolean;
}

export interface AttendanceDaily {
  employee_id: string;
  employee_uuid: string;
  full_name: string;
  days: AttendanceDailyDay[];
  state: { can_edit_days: boolean };
}

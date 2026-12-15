export type PayslipAccess = "direct" | "on_request";
export type PayslipRequestStatus = "pending" | "issued" | "rejected";

/** The pay structure: names of the earnings and deductions, never amounts. */
export interface EmployeeSalaryTemplate {
  structure_name: string;
  earnings: string[];
  deductions: string[];
}

/** One month as an employee sees it when payslips are issued on request. The server sends no pay figures. */
export interface PayslipSummary {
  id: string;
  cycle_start: string;
  cycle_end: string;
  pay_date: string | null;
  status: string;
  total_working_days: number;
  lop_days: string;
  paid_days: string;
  request: { id: string; status: PayslipRequestStatus; decision_note: string; has_file: boolean } | null;
}

export interface PayslipRequestRow {
  id: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  branch: string;
  payslip: string;
  period: string;
  net_pay: string;
  reason: string;
  status: PayslipRequestStatus;
  has_file: boolean;
  signed_file_name: string;
  decision_note: string;
  decided_by_name: string;
  decided_at: string | null;
  created_at: string;
}

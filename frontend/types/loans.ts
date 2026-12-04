export type LoanStatus = "active" | "closed" | "foreclosed";
export type EmiStatus = "pending" | "deducted" | "skipped" | "deferred";
export type LoanInterestType = "none" | "simple" | "reducing";

export interface LoanType {
  id: string;
  code: string;
  name: string;
  interest_type: LoanInterestType;
  interest_rate: string;
  max_amount: string | null;
  max_tenure_months: number;
  is_active: boolean;
}

export interface LoanTypeWriteRequest {
  code?: string;
  name: string;
  interest_type: LoanInterestType;
  interest_rate: string;
  max_amount: string | null;
  max_tenure_months: number;
  is_active: boolean;
}

export interface EmployeeLoan {
  id: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  loan_type: string;
  loan_type_name: string;
  loan_type_code?: string;
  interest_type?: LoanInterestType;
  interest_rate?: string;
  principal_amount: string;
  monthly_installment: string | null;
  tenure_months: number;
  disbursement_date: string;
  outstanding_balance: string;
  recovered_amount: string;
  status: LoanStatus;
  notes: string;
  approved_by_name: string;
  created_at: string;
}

export interface LoanEmi {
  id: string;
  installment_number: number;
  due_date: string;
  principal_component: string;
  interest_component: string;
  emi_amount: string;
  status: EmiStatus;
  deducted_in_cycle: string | null;
  cycle_label: string;
}

export interface EmployeeLoanDetail extends EmployeeLoan {
  schedule: LoanEmi[];
}

export interface LoanCreateRequest {
  employee_code: string;
  loan_type: string | null;
  principal_amount: string;
  monthly_installment: string | null;
  tenure_months: number | null;
  disbursement_date: string;
  notes: string;
}

export type LoanRequestStatus = "pending" | "approved" | "rejected" | "cancelled";

/** An employee's loan / salary advance request (Admin approves and sets the EMI, which creates the loan). */
export interface LoanRequestRow {
  id: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  amount: string;
  requested_installment: string | null;
  reason: string;
  status: LoanRequestStatus;
  decision_note: string;
  decided_by_name: string;
  decided_at: string | null;
  loan: string | null;
  monthly_installment: string | null;
  created_at: string;
}

export interface LoanSummary {
  pending_requests: number;
  approved_requests: number;
  rejected_requests: number;
  active_loans: number;
  closed_loans: number;
  foreclosed_loans: number;
  total_principal_active: string;
  total_disbursed: string;
  total_outstanding: string;
  total_recovered: string;
  reserved_emis_count: number;
}

export interface LoanAuditEntry {
  id: number;
  action: string;
  action_label: string;
  summary: string;
  actor_name: string;
  actor_email: string;
  object_id: string;
  changes: Record<string, unknown>;
  branch: string;
  ip_address: string | null;
  created_at: string;
}

export type LoanStatus = "active" | "closed" | "foreclosed";
export type EmiStatus = "pending" | "deducted" | "skipped" | "deferred";
export type LoanInterestType = "none" | "simple" | "reducing";
/** flexible: no EMI, Admin enters what each payroll recovers. schedule: the older fixed monthly plan. */
export type LoanRepaymentMode = "flexible" | "schedule";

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

/** Principal and interest together, worked out by the server. */
export interface LoanTotals {
  payable: string;
  paid: string;
  left: string;
  interest: string;
  paid_through_payroll: string;
  paid_outside: string;
  interest_waived: string;
  instalments_paid: number;
  instalments_left: number;
  months_missed: number;
  next_due_date: string | null;
  next_amount: string;
}

export interface EmployeeLoan {
  id: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  loan_type: string;
  loan_type_name: string;
  loan_type_code?: string;
  repayment_mode: LoanRepaymentMode;
  interest_type?: LoanInterestType;
  interest_rate?: string;
  principal_amount: string;
  monthly_installment: string | null;
  tenure_months: number;
  disbursement_date: string;
  outstanding_balance: string;
  recovered_amount: string;
  /** The first deduction, when it is not simply one month after the loan was given. */
  first_due_date: string | null;
  closed_on: string | null;
  totals: LoanTotals;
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
  /** The month the payroll pays, e.g. "Dec 2026" (empty when not on a payroll). */
  pay_month: string;
  /** What this month was before HR changed it. */
  original_amount: string | null;
  change_note: string;
  /** Why this month can no longer be changed; empty while it can. */
  lock_reason: string;
}

export type LoanPaymentMethod = "cash" | "bank_transfer" | "upi" | "cheque";

/** Money paid back outside payroll, with its proof. */
export interface LoanPayment {
  id: string;
  amount: string;
  principal_component: string;
  interest_component: string;
  interest_waived: string;
  paid_on: string;
  method: LoanPaymentMethod;
  method_label: string;
  reference_number: string;
  proof_name: string;
  notes: string;
  is_closing: boolean;
  recorded_by_name: string;
  voided_at: string | null;
  void_reason: string;
  created_at: string;
}

/** The employee's own view of a recorded loan. */
export interface MyLoan extends EmployeeLoanDetail {
  transactions: LoanTransaction[];
}

export interface LoanPaymentRequest {
  amount: string;
  paid_on: string;
  method: LoanPaymentMethod;
  reference_number: string;
  notes: string;
  closes_loan: boolean;
  waive_interest: boolean;
  proof: File | null;
}

interface LoanPosition {
  months_left: number;
  last_due_date: string | null;
  last_amount: string | null;
  /** Principal and interest still to repay. */
  left: string;
  principal_left: string;
  interest_left: string;
  /** Net pay on the calculated payroll this month is on, if any. */
  net_pay: string | null;
}

/** What a change would do, tried out by the server and not saved. */
export interface LoanChangePreview {
  before: LoanPosition;
  after: LoanPosition;
  plan: { due_date: string; amount: string; principal: string; interest: string; left_after: string }[];
}

export interface LoanPayoff {
  on: string;
  principal: string;
  interest: string;
  total: string;
}

export interface LoanTransaction {
  id: string;
  date: string;
  kind: "given" | "payroll" | "payment" | "voided" | "missed" | "settled";
  title: string;
  detail: string;
  given: string;
  paid: string;
  principal: string;
  interest: string;
  balance: string;
}

export type LoanDocumentKind = "agreement" | "closure" | "statement" | "excel";

/** One loan deduction on a payroll that is being run. */
export interface CycleLoanRecovery extends LoanEmi {
  loan: string;
  employee_name: string;
  employee_code: string;
  loan_type_name: string;
  outstanding_balance: string;
  net_pay: string;
}

export interface CycleLoanRecoveries {
  lock_reason: string;
  rows: CycleLoanRecovery[];
}

/** A flexible loan (no EMI) of an employee on the payroll being run, with what this payroll recovers. */
export interface FlexibleLoanRecovery {
  loan: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  loan_type_name: string;
  principal_amount: string;
  outstanding_balance: string;
  /** The most this payroll may recover: the balance less what other unpaid payrolls already take. */
  recoverable: string;
  /** Entered for this payroll; "0.00" when nothing is recovered this month. */
  amount: string;
  net_pay: string;
}

export interface CycleFlexibleRecoveries {
  lock_reason: string;
  pay_month: string;
  rows: FlexibleLoanRecovery[];
}

/** Recording a flexible loan: who, how much, when given. */
export interface FlexibleLoanCreateRequest {
  employee_code: string;
  loan_type: string | null;
  principal_amount: string;
  disbursement_date: string;
  notes: string;
}

export interface EmployeeLoanDetail extends EmployeeLoan {
  schedule: LoanEmi[];
  payments: LoanPayment[];
}

/** The repayment terms HR agrees with the employee (recording a loan, or approving a request). */
export interface LoanTermsRequest {
  loan_type: string | null;
  interest_type: LoanInterestType;
  interest_rate: string | null;
  monthly_installment: string | null;
  tenure_months: number | null;
  disbursement_date: string;
  first_due_date: string | null;
}

export interface LoanCreateRequest extends LoanTermsRequest {
  employee_code: string;
  principal_amount: string;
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

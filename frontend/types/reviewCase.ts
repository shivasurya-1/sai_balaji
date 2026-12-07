// Review Cases: one review of one person, run on one page and directed by Admin (backend apps/performance/serializers_cases.py).

export type CaseStatus = "open" | "decided" | "closed";
export type StepStatus = "waiting" | "submitted" | "cancelled";
export type PersonRole = "employee" | "reporting_manager" | "managers_manager" | "branch_admin" | "site_in_charge" | "other";
export type QuestionKind = "rating" | "text" | "choice";

export interface CasePerson {
  id: string;
  name: string;
  employee_id: string;
  designation: string;
  branch: string;
  department: string;
}

export interface Question {
  id: string;
  text: string;
  kind: QuestionKind;
  options: string[];
  required: boolean;
}

export type AnswerValue = string | number;

export interface CaseSummary {
  id: string;
  number: string;
  case_type: string;
  type_label: string;
  title: string;
  status: CaseStatus;
  due_date: string | null;
  created_at: string;
  employee: CasePerson;
  opened_by: string;
  /** Admin only: how many requests are still waiting / have been answered. */
  waiting?: number;
  received?: number;
  needs_next_step?: boolean;
}

/** An input someone sent, as the viewer may see it (Admin: all; others: only what Admin shared with them). */
export interface SharedInput {
  id: string;
  step_no: number;
  author: string;
  role_label: string;
  rating: number | null;
  rating_label: string;
  answers: { question: string; kind: QuestionKind; answer: AnswerValue }[];
  comment: string;
  submitted_at: string | null;
}

/** A step as Admin sees it in the tracker. */
export interface AdminStep {
  id: string;
  step_no: number;
  person: CasePerson;
  role_label: string;
  status: StepStatus;
  due_date: string | null;
  submitted_at: string | null;
  shown: { source_id: string; hide_author: boolean }[];
  question_count: number;
}

/** A step as the person asked sees it: the questions and their own answers. */
export interface MyStep {
  id: string;
  step_no: number;
  role_label: string;
  questions: Question[];
  ask_rating: boolean;
  due_date: string | null;
  status: StepStatus;
  answers: Record<string, AnswerValue>;
  rating: number | null;
  comment: string;
  submitted_at: string | null;
  is_about_self: boolean;
}

export interface CaseDecisionView {
  outcome: string;
  outcome_label: string;
  /** Set when the decision opened a separation request (probation not confirmed). */
  separation_id?: string | null;
  rating: number | null;
  rating_label: string;
  note: string;
  effective_date: string | null;
  decided_by: string;
  decided_at: string;
  /** A pay change or promotion: raised as a personnel action that a second person approves. */
  pay?: PayOutcomeView | null;
  /** When Admin shared the result with the employee, and when they acknowledged it. */
  shared_at?: string | null;
  acknowledged_at?: string | null;
}

/** Month-by-month arrears (or recovery, when negative) for months already paid. Amounts are decimal strings. */
export interface ArrearsPreview {
  months: { month: string; paid_ctc: string; paid_earned: string; corrected_earned: string; share_of_month: string; difference: string }[];
  not_computed: string[];
  total: string;
  /** First day of the payroll month the total is paid (or recovered) in. */
  pay_month: string;
}

export interface PayOutcomeView {
  action_request_id: string;
  status: "pending" | "applied" | "rejected" | "cancelled" | "failed" | "missing";
  status_label: string;
  /** The approval step it is waiting for, while pending. */
  waiting_for: string;
  annual_ctc: string | null;
  previous_ctc: string | null;
  reason: string | null;
  position_title: string | null;
  arrears_preview: ArrearsPreview | null;
  arrears_applied: ArrearsPreview | null;
  arrears_adjustment_id: string | null;
}

export type PayDecision = "pay_change" | "promote" | "no_change";

export interface PayOptions {
  current_ctc: string | null;
  current_designation: string;
  pay_reasons: { value: string; label: string }[];
  promotion_reasons: { value: string; label: string }[];
  positions: { id: string; title: string; unit: string }[];
}

export interface CaseEventView {
  kind: string;
  text: string;
  at: string;
}

export interface CaseDetail extends CaseSummary {
  viewer: "admin" | "participant";
  rating_labels: Record<string, string>;
  inputs: SharedInput[];
  steps?: AdminStep[];
  decision?: CaseDecisionView | null;
  events?: CaseEventView[];
  my_steps?: MyStep[];
  close_reason?: string;
  /** Admin only, probation reviews: the current probation end, extensions so far, employment status. */
  probation?: { end: string | null; extensions: number; employment_status: string; joined: string | null };
}

export interface SuggestedPerson {
  user_id: string;
  name: string;
  employee_id: string;
  designation: string;
  role: PersonRole;
  role_label: string;
  note: string;
}

export interface QuestionnaireOption {
  id: string;
  name: string;
  description: string;
  question_count: number;
  questions: Question[];
}

export interface ReviewTask {
  kind: "input" | "next_step" | "overdue";
  id: string;
  case_id: string;
  number: string;
  title: string;
  detail?: string;
  due_date: string | null;
  days_left: number | null;
}

export interface Paged<T> {
  count: number;
  results: T[];
}

export interface ReviewTasksPage extends Paged<ReviewTask> {
  is_review_admin: boolean;
}

/** One person in Admin's "what next?" card, as sent to the API. */
export interface StepRequestBody {
  person: string;
  role: PersonRole;
  due_date: string;
  share_ids: string[];
  hide_author_ids: string[];
  questionnaire_id: string | null;
  ask_rating: boolean;
}

/** What the person did in the review period (backend services_case_evidence.work_evidence). */
export interface WorkEvidence {
  period: { start: string; end: string };
  joined: string | null;
  employment_status: string;
  sites: { project: string; code: string; from: string; to: string | null; in_charge: string; status: string }[];
  assignments: { project: string; role: string; milestone: string; allocation_percent: number | null; status: string }[];
  attendance: {
    working_days: number; present_days: number; absent_days: number; half_days: number; leave_days: number;
    late_marks: number; sundays_worked: number; overtime_hours: number; attendance_percent: number | null;
  };
  leave: { type: string; days: number }[];
  goals: { total: number; completed: number; at_risk: number; on_track: number };
  previous_reviews: { number: string; title: string; decided_at: string | null; rating: number | null; rating_label: string }[];
  /** Admin only. */
  current_annual_ctc?: number | null;
}

export type ProbationOutcome = "confirm" | "extend" | "not_confirm";

/** One person in the probation pipeline (ending soon, or ended without a decision). */
export interface ProbationRow {
  employee: { id: string; name: string; employee_id: string; designation: string; branch: string };
  probation_end: string;
  days_left: number;
  extensions: number;
  case_id: string | null;
  case_number: string | null;
}

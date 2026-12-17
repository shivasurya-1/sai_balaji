// Review settings, company cycles and the employee's shared result (backend: apps/performance views case_settings,
// case_cycles, case_results).

export interface ReviewSettingsData {
  probation_alert_days: number;
  /** ISO date: probation reviews are only for people who joined on or after it. */
  probation_reviews_from: string;
  reminder_every_days: number;
  reminders_enabled: boolean;
}

export type RuleKind = "company" | "branch" | "department" | "team" | "person";

export interface CycleRule {
  id: string;
  kind: RuleKind;
  kind_label: string;
  value: string;
  label: string;
  is_exclude: boolean;
}

export type CycleStatus = "draft" | "live" | "paused" | "closed" | "stopped";

export interface CyclePreview {
  count: number;
  by_branch: { branch: string; count: number }[];
  people: { id: string; name: string; employee_id: string; branch: string; designation: string }[];
}

export interface CycleData {
  id: string;
  name: string;
  status: CycleStatus;
  status_label: string;
  period_start: string;
  period_end: string;
  due_date: string | null;
  exclude_probation: boolean;
  exclude_on_notice: boolean;
  joined_before: string | null;
  status_reason: string;
  progress: { total: number; open: number; decided: number; closed: number };
  rules: CycleRule[];
  /** Only before launch. */
  preview?: CyclePreview | null;
}

export interface BoardRow {
  id: string;
  number: string;
  status: "open" | "decided" | "closed";
  employee: { name: string; employee_id: string; branch: string; designation: string };
  received: number;
  waiting: number;
  rating: number | null;
  rating_label: string;
  outcome: string | null;
  shared: boolean;
}

/** What the employee sees once Admin shares the result: the decision only, never anyone's input. */
export interface EmployeeResult {
  id: string;
  number: string;
  title: string;
  case_type: string;
  period: { start: string | null; end: string | null };
  outcome: string;
  outcome_label: string;
  rating: number | null;
  rating_label: string;
  note: string;
  effective_date: string | null;
  new_ctc: string | null;
  new_position: string | null;
  shared_at: string;
  acknowledged_at: string | null;
}

/** The case page for the reviewed employee once their result is shared (backend views/cases.py ReviewCaseDetailView). */
export interface EmployeeCaseView {
  viewer: "employee";
  result: EmployeeResult;
}

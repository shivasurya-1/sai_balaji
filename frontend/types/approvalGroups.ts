// Settings > Approval rules > Groups: approval rules per group of employees (backend apps/accounts/models_approval_groups.py).

export type GroupApproverKind =
  | "reporting_manager" | "hr" | "project_manager" | "department_head" | "role_any" | "role_branch" | "seat" | "person" | "auto_approve";

export type GroupWorkflowType = "leave" | "expense" | "attendance_correction" | "wfh" | "timesheet";

export interface GroupLevel {
  level: number;
  approver_kind: GroupApproverKind;
  /** Server-made text for the level, e.g. "Head Office HR (company-wide)". */
  label?: string;
  approver_user: string | null;
  approver_position: string | null;
  approver_template: string | null;
  is_inform_only: boolean;
}

export interface ApprovalGroup {
  id: string;
  name: string;
  description: string;
  priority: number;
  is_active: boolean;
  branch_kind: "" | "head_office" | "other";
  chief_filter: "" | "chief" | "not_chief";
  site_filter: "" | "at_site" | "not_at_site" | "listed_sites";
  branches: string[];
  role_templates: string[];
  org_units: string[];
  sites: string[];
  /** Levels by workflow; a workflow missing here is decided by the next group or the company-wide rule. */
  levels: Partial<Record<GroupWorkflowType, GroupLevel[]>>;
}

export type ApprovalGroupForm = Omit<ApprovalGroup, "id" | "levels">;

export interface PickOption { value: string; label: string }

export interface ApprovalRoutingOptions {
  workflows: PickOption[];
  approver_kinds: PickOption[];
  branch_kinds: PickOption[];
  chief_filters: PickOption[];
  site_filters: PickOption[];
  branches: PickOption[];
  roles: PickOption[];
  org_units: PickOption[];
  seats: PickOption[];
  sites: PickOption[];
  people: { id: string; employee_id: string; full_name: string; department: string }[];
}

export interface ApprovalRoutingSettings {
  fallback_template: string | null;
  options: ApprovalRoutingOptions;
}

export interface ApprovalGroupPage {
  count: number;
  results: ApprovalGroup[];
}

/** The levels being edited for one group and one workflow. */
export interface LevelsDraft {
  groupId: string;
  groupName: string;
  workflow: GroupWorkflowType;
  rows: GroupLevel[];
}

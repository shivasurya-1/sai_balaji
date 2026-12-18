// Pure helpers for the approval-group settings screen: describing a group's criteria and levels in words, the blank form,
// and the same level checks the server applies (so the Save button explains itself before a round trip).

import type { ApprovalGroup, ApprovalGroupForm, ApprovalRoutingOptions, GroupLevel, PickOption } from "@/types/approvalGroups";

export const MAX_LEVELS = 3;
export const MAX_APPROVING_LEVELS = 2;

/** Which extra pick a level kind needs: a person, a seat or a role. */
export function targetOf(kind: GroupLevel["approver_kind"]): "approver_user" | "approver_position" | "approver_template" | null {
  if (kind === "person") return "approver_user";
  if (kind === "seat") return "approver_position";
  if (kind === "role_any" || kind === "role_branch") return "approver_template";
  return null;
}

export function blankLevel(level: number): GroupLevel {
  return { level, approver_kind: "department_head", approver_user: null, approver_position: null, approver_template: null, is_inform_only: false };
}

export function blankGroup(priority: number): ApprovalGroupForm {
  return {
    name: "", description: "", priority, is_active: true, branch_kind: "", chief_filter: "", site_filter: "",
    branches: [], role_templates: [], org_units: [], sites: [],
  };
}

export function groupToForm(group: ApprovalGroup): ApprovalGroupForm {
  return {
    name: group.name, description: group.description, priority: group.priority, is_active: group.is_active,
    branch_kind: group.branch_kind, chief_filter: group.chief_filter, site_filter: group.site_filter,
    branches: group.branches, role_templates: group.role_templates, org_units: group.org_units, sites: group.sites,
  };
}

/** Why these levels cannot be saved, or "" when they can. Mirrors ApprovalGroupLevelsSerializer. */
export function levelsProblem(rows: GroupLevel[]): string {
  const isMissingTarget = rows.some(row => { const target = targetOf(row.approver_kind); return target !== null && !row[target]; });
  if (isMissingTarget) return "Choose who each level means.";
  const approving = rows.filter(row => !row.is_inform_only).length;
  const isAuto = rows.some(row => !row.is_inform_only && row.approver_kind === "auto_approve");
  if (isAuto && approving > 1) return '"No approval" must be the only approving level; other levels can only be inform-only.';
  if (rows.length > 0 && approving === 0) return "At least one level must approve; inform-only levels never decide a request.";
  if (approving > MAX_APPROVING_LEVELS) return "A request can wait for at most two approvers; make the others inform-only.";
  return "";
}

const labelIn = (options: PickOption[], value: string): string => options.find(option => option.value === value)?.label ?? "";
const names = (options: PickOption[], values: string[]): string => values.map(value => labelIn(options, value)).filter(Boolean).join(", ");

/** "Head Office · role: Project Manager · works at a site" - who the group covers, in words. */
export function describeCriteria(group: ApprovalGroupForm, options: ApprovalRoutingOptions | null): string {
  if (!options) return "";
  const parts: string[] = [];
  if (group.branch_kind) parts.push(labelIn(options.branch_kinds, group.branch_kind));
  if (group.branches.length) parts.push(`branch: ${names(options.branches, group.branches)}`);
  if (group.role_templates.length) parts.push(`role: ${names(options.roles, group.role_templates)}`);
  if (group.org_units.length) parts.push(`unit: ${names(options.org_units, group.org_units)}`);
  if (group.chief_filter) parts.push(labelIn(options.chief_filters, group.chief_filter).toLowerCase());
  if (group.site_filter === "listed_sites") parts.push(`works at: ${names(options.sites, group.sites)}`);
  else if (group.site_filter) parts.push(labelIn(options.site_filters, group.site_filter).toLowerCase());
  return parts.length ? parts.join(" · ") : "Everyone";
}

/** "L1 Department head → L2 Head Office HR (company-wide) · informs Executive Director (seat)". */
export function describeLevels(rows: GroupLevel[] | undefined): string {
  if (!rows || rows.length === 0) return "";
  const deciding = rows.filter(row => !row.is_inform_only).map((row, index) => `L${index + 1} ${row.label ?? row.approver_kind}`);
  const informed = rows.filter(row => row.is_inform_only).map(row => row.label ?? row.approver_kind);
  return [deciding.join(" → "), informed.length ? `informs ${informed.join(", ")}` : ""].filter(Boolean).join(" · ");
}

/** What a level row's target dropdown offers for its kind. */
export function targetOptions(kind: GroupLevel["approver_kind"], options: ApprovalRoutingOptions | null): PickOption[] {
  if (!options) return [];
  if (kind === "person") return options.people.map(person => ({ value: person.id, label: `${person.full_name} (${person.employee_id})` }));
  if (kind === "seat") return options.seats;
  if (kind === "role_any" || kind === "role_branch") return options.roles;
  return [];
}

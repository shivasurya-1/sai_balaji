// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";

const api = vi.hoisted(() => ({ post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn() }));
const refetch = vi.hoisted(() => vi.fn());
const state = vi.hoisted(() => ({ groups: [] as Array<Record<string, unknown>> }));

vi.mock("@/lib/clientApi", () => ({ default: api }));
vi.mock("@/lib/api/endpoints", () => ({
  API: { settings: { approvalGroups: { list: "/groups/", routing: "/routing/", detail: (id: string) => `/groups/${id}/`, levels: (id: string) => `/groups/${id}/levels/` } } },
}));

const OPTIONS = {
  workflows: [{ value: "leave", label: "Leave Request" }, { value: "attendance_correction", label: "Attendance Correction" }],
  approver_kinds: [
    { value: "department_head", label: "Department head" }, { value: "role_any", label: "Anyone holding a role (company-wide)" },
    { value: "seat", label: "Whoever holds a named seat" },
  ],
  branch_kinds: [{ value: "", label: "Any branch" }, { value: "head_office", label: "Head Office" }],
  chief_filters: [{ value: "", label: "Anyone" }, { value: "chief", label: "Heads a unit" }],
  site_filters: [{ value: "", label: "Anyone" }, { value: "at_site", label: "Works at a site" }],
  branches: [{ value: "b1", label: "Head Office" }], roles: [{ value: "r1", label: "Head Office HR" }],
  org_units: [], seats: [{ value: "s1", label: "Executive Director - Management" }], sites: [], people: [],
};

vi.mock("@/hooks/useFetch", () => ({
  useFetch: (url: string) => url === "/routing/"
    ? { data: { fallback_template: "r1", options: OPTIONS }, loading: false, error: null, refetch }
    : { data: { count: state.groups.length, results: state.groups }, loading: false, error: null, refetch },
}));

import ApprovalGroupsSection from "./_components/ApprovalGroupsSection";
import { describeLevels, levelsProblem } from "@/lib/approvalGroups";

const GROUP = {
  id: "g1", name: "Head Office department employees", description: "", priority: 100, is_active: true, branch_kind: "head_office",
  chief_filter: "", site_filter: "", branches: [], role_templates: [], org_units: [], sites: [],
  levels: { leave: [
    { level: 1, approver_kind: "department_head", label: "Department head", approver_user: null, approver_position: null, approver_template: null, is_inform_only: false },
    { level: 2, approver_kind: "role_any", label: "Head Office HR (company-wide)", approver_user: null, approver_position: null, approver_template: "r1", is_inform_only: false },
  ] },
};

beforeEach(() => {
  state.groups = [GROUP];
  Object.values(api).forEach(fn => { fn.mockReset(); fn.mockResolvedValue({}); });
  refetch.mockReset();
});
afterEach(cleanup);

describe("approval group helpers", () => {
  it("describes levels with inform-only people apart", () => {
    expect(describeLevels([
      { level: 1, approver_kind: "seat", label: "Director (seat)", approver_user: null, approver_position: "s", approver_template: null, is_inform_only: false },
      { level: 2, approver_kind: "role_any", label: "Head Office HR (company-wide)", approver_user: null, approver_position: null, approver_template: "r", is_inform_only: true },
    ])).toBe("L1 Director (seat) · informs Head Office HR (company-wide)");
  });
  it("refuses levels the server would refuse", () => {
    const level = (n: number, inform = false) => ({ level: n, approver_kind: "department_head" as const, approver_user: null, approver_position: null, approver_template: null, is_inform_only: inform });
    expect(levelsProblem([level(1, true)])).toContain("At least one level must approve");
    expect(levelsProblem([level(1), level(2), level(3)])).toContain("at most two approvers");
    expect(levelsProblem([{ ...level(1), approver_kind: "seat" }])).toBe("Choose who each level means.");
    expect(levelsProblem([level(1), level(2, true)])).toBe("");
  });
});

describe("the approval groups section", () => {
  it("lists each group with who it covers and its levels per workflow", () => {
    render(<ApprovalGroupsSection />);
    const row = within(screen.getByRole("listitem", { name: GROUP.name }));
    expect(row.getByText("Head Office")).toBeTruthy();
    expect(row.getByText("L1 Department head → L2 Head Office HR (company-wide)")).toBeTruthy();
    expect(row.getByText("Not set here (next group or company-wide rule)")).toBeTruthy();
  });

  it("adds a group", async () => {
    render(<ApprovalGroupsSection />);
    fireEvent.click(screen.getByRole("button", { name: /Add group/ }));
    const dialog = within(screen.getByRole("dialog"));
    fireEvent.change(dialog.getByLabelText("Name *"), { target: { value: "Power Controls employees" } });
    fireEvent.change(dialog.getByLabelText("Branch"), { target: { value: "head_office" } });
    fireEvent.click(dialog.getByRole("button", { name: "Save group" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/groups/", expect.objectContaining({ name: "Power Controls employees", branch_kind: "head_office", priority: 110 })));
    expect(refetch).toHaveBeenCalled();
  });

  it("edits a workflow's levels with an inform-only level and a named seat", async () => {
    render(<ApprovalGroupsSection />);
    fireEvent.click(screen.getByRole("button", { name: `Edit Attendance Correction levels for ${GROUP.name}` }));
    const dialog = within(screen.getByRole("dialog"));
    fireEvent.change(dialog.getByLabelText("Level 1 approver"), { target: { value: "seat" } });
    expect((dialog.getByRole("button", { name: "Save levels" }) as HTMLButtonElement).disabled).toBe(true);   // seat not chosen yet
    fireEvent.change(dialog.getByLabelText("Level 1 who"), { target: { value: "s1" } });
    fireEvent.click(dialog.getByRole("button", { name: /Add level/ }));
    fireEvent.click(dialog.getAllByLabelText("Inform only")[1]);
    fireEvent.click(dialog.getByRole("button", { name: "Save levels" }));
    await waitFor(() => expect(api.put).toHaveBeenCalledWith("/groups/g1/levels/", {
      workflow_type: "attendance_correction",
      levels: [
        { level: 1, approver_kind: "seat", approver_user: null, approver_position: "s1", approver_template: null, is_inform_only: false },
        { level: 2, approver_kind: "department_head", approver_user: null, approver_position: null, approver_template: null, is_inform_only: true },
      ],
    }));
  });

  it("changes the fallback role and shows a server refusal", async () => {
    api.patch.mockRejectedValueOnce({ response: { data: { message: "That role does not exist." } } });
    render(<ApprovalGroupsSection />);
    fireEvent.change(screen.getByLabelText("Fallback approver role"), { target: { value: "" } });
    await waitFor(() => expect(api.patch).toHaveBeenCalledWith("/routing/", { fallback_template: null }));
    fireEvent.click(screen.getByRole("button", { name: `Edit group ${GROUP.name}` }));
    await waitFor(() => expect(within(screen.getByRole("dialog")).queryByRole("alert")).toBeNull());       // opening clears it
  });
});

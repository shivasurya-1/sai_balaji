// @vitest-environment jsdom
// The run's Approval step in "HR only" mode reuses the managers' attendance screen: rows carry the payslip's LOP / paid days,
// a day is changed through the HR attendance editor (reason required, sent to the record endpoint), Continue stays locked until
// "Submit attendance" goes through approve-attendance, and a submitted run is read-only with who submitted it.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API } from "@/lib/api/endpoints";
import type { AttendanceDaily, CycleAttendanceSummary } from "@/types/payroll";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn() }));
const toast = vi.hoisted(() => ({ showToast: vi.fn() }));
vi.mock("@/lib/clientApi", () => ({ default: { get: api.get, post: api.post, patch: api.patch } }));
vi.mock("@/components/ToastProvider", () => ({ useToast: () => toast }));

import HrAttendanceApprovalStep from "./HrAttendanceApprovalStep";

const PENDING: CycleAttendanceSummary["cycle"] = {
  id: "cycle-1", cycle_start: "2025-11-01", cycle_end: "2025-11-30", pay_date: "2025-12-01", status: "attendance_pending",
  l1_approver: null, l2_approver: null, l1_approved_at: null, l2_approved_at: null, hr_self_approved_at: null,
  manager_approvals: [], mgr_approved_count: 0, mgr_total_count: 0, mgr_all_approved: false, current_user_pending: false,
  approval_levels: "HR", is_submitted: false, can_edit_days: true, submitted_by: null, submitted_at: null,
};

function summary(cycle = PENDING): CycleAttendanceSummary {
  return { cycle, employees: [{
    employee_id: "E1125001", employee_uuid: "emp-1", full_name: "Asha Example", department: "Ops", designation: "Executive",
    present_days: 22, late_days: 3, half_days: 1, absent_days: 2, on_leave_days: 0, lop_days: 4.5, working_hours: 180,
    in_payroll: true, pay_days: 30, late_lop: 1, leave_lop: 1, paid_days: 25.5,
  }] };
}

const DAILY: AttendanceDaily = {
  employee_id: "E1125001", employee_uuid: "emp-1", full_name: "Asha Example", state: { can_edit_days: true },
  days: [
    { date: "2025-11-03", day: "Mon", status: "absent", status_label: "Absent", working_hours: 0, is_flagged: true, record_id: "r1",
      clock_in: "", clock_out: "", note: "", leave: null, hr_changed: false, in_window: true },
    { date: "2025-11-12", day: "Wed", status: "no_record", status_label: "No Record", working_hours: 0, is_flagged: false, record_id: null,
      clock_in: "", clock_out: "", note: "", leave: { type: "Leave without pay", is_unpaid: true }, hr_changed: false, in_window: true },
  ],
};

function serve(cycle = PENDING) {
  api.get.mockImplementation((url: string) => Promise.resolve({
    data: { success: true, message: "", data: url === API.payroll.attendanceSummary("cycle-1") ? summary(cycle) : DAILY },
  }));
}

beforeEach(() => { api.get.mockReset(); api.post.mockReset(); api.patch.mockReset(); toast.showToast.mockReset(); });
afterEach(() => cleanup());

describe("HrAttendanceApprovalStep", () => {
  it("shows each employee with the payslip figures and keeps Continue locked until submitted", async () => {
    serve();
    render(<HrAttendanceApprovalStep cycleId="cycle-1" onNext={vi.fn()} onBack={vi.fn()} />);
    const row = await screen.findByRole("row", { name: /Attendance of Asha Example/ });
    expect(row.textContent).toContain("4.5");
    expect(row.textContent).toContain("25.5");
    expect((screen.getByRole("button", { name: /Continue/ }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole("button", { name: /Submit attendance/ })).toBeTruthy();
  });

  it("changes a day through the HR attendance editor, with a reason", async () => {
    serve();
    api.patch.mockResolvedValue({ data: { success: true, message: "", data: { record_id: "r1" } } });
    render(<HrAttendanceApprovalStep cycleId="cycle-1" onNext={vi.fn()} onBack={vi.fn()} />);
    fireEvent.click(await screen.findByRole("row", { name: /Attendance of Asha Example/ }));
    const day = await screen.findByTestId("day-2025-11-03");
    expect(screen.getByTestId("day-2025-11-12").textContent).toContain("unpaid");
    fireEvent.click(within(day).getByRole("button", { name: /Change/ }));
    fireEvent.change(screen.getAllByRole("combobox")[0], { target: { value: "present" } });
    fireEvent.click(screen.getByRole("button", { name: /Save Changes/ }));
    expect(toast.showToast).toHaveBeenCalledWith(expect.stringContaining("Reason is required"), "error");
    expect(api.patch).not.toHaveBeenCalled();
    fireEvent.change(screen.getByPlaceholderText(/Biometric device failure/), { target: { value: "Biometric missed the punch" } });
    fireEvent.click(screen.getByRole("button", { name: /Save Changes/ }));
    await waitFor(() => expect(api.patch).toHaveBeenCalledWith(API.attendance.record("r1"), {
      status: "present", clock_in: null, clock_out: null, note: "", reason: "Biometric missed the punch",
    }));
  });

  it("submits attendance through approve-attendance after confirming", async () => {
    serve();
    api.post.mockResolvedValue({ data: { success: true, message: "", data: {} } });
    render(<HrAttendanceApprovalStep cycleId="cycle-1" onNext={vi.fn()} onBack={vi.fn()} />);
    fireEvent.click(await screen.findByRole("button", { name: /Submit attendance/ }));
    expect(screen.getByText(/Attendance for 1 employees will be approved/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Confirm and submit" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith(API.payroll.approveAttendance("cycle-1"), { level: "HR", comment: "" }));
  });

  it("shows a submitted run read-only with who submitted it, and lets the run go on", async () => {
    serve({ ...PENDING, status: "payslips_generated", is_submitted: true, can_edit_days: false,
            submitted_by: "Review Admin", submitted_at: "2025-12-01T10:00:00Z" });
    const onNext = vi.fn();
    render(<HrAttendanceApprovalStep cycleId="cycle-1" onNext={onNext} onBack={vi.fn()} />);
    expect(await screen.findByText(/Submitted by Review Admin on/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Submit attendance/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Continue/ }));
    expect(onNext).toHaveBeenCalled();
  });
});

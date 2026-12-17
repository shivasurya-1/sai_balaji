// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("@/lib/clientApi", () => ({ default: api }));
vi.mock("@/hooks/usePermission", () => ({ usePermission: () => true }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

import { ToastProvider } from "@/components/ToastProvider";
import JoiningPromisesModal from "./JoiningPromisesModal";
import PromisesDueCard from "./PromisesDueCard";

const ROW = {
  id: "p-1", employee_id: "E1226001", employee_name: "Asha Rao", joined_on: "2026-06-20", kind: "pay_rise", kind_label: "Pay rise",
  details: "Raise to 30,000", months: 6, due_date: "2026-12-20", is_date_moved: false, days_left: 3, status: "open", status_label: "Open",
  note: "", recorded_by: "HR", closed_by: "", closed_at: null,
};
const answer = (results: unknown[], counts: object) => ({ data: { data: { count: results.length, page: 1, page_size: 20, total_pages: 1, results, counts } } });

beforeEach(() => {
  api.get.mockResolvedValue(answer([ROW], { open: 4, due: 1, overdue: 0 }));
  api.post.mockResolvedValue({ data: { data: ROW } });
});
afterEach(() => { cleanup(); vi.clearAllMocks(); });
const open = (props = {}) => render(<ToastProvider><JoiningPromisesModal onClose={() => {}} {...props} /></ToastProvider>);

describe("joining promises list", () => {
  it("shows who, what and when", async () => {
    open();
    expect(await screen.findByText("Asha Rao")).toBeTruthy();
    expect(screen.getByText(/Raise to 30,000/)).toBeTruthy();
    expect(screen.getByText("Due in 3 days")).toBeTruthy();
  });

  it("closes one as done and reads the list again", async () => {
    open();
    fireEvent.click(await screen.findByRole("button", { name: "Done" }));
    fireEvent.click(screen.getByRole("button", { name: "Mark as done" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/joining-promises/p-1/decision/", { decision: "kept", note: "", due_date: null }));
    await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2));
  });

  it("asks for a reason before closing one that is not going ahead", async () => {
    open();
    fireEvent.click(await screen.findByRole("button", { name: "Not going ahead" }));
    expect(screen.getByRole("button", { name: "Close promise" })).toHaveProperty("disabled", true);
    fireEvent.change(screen.getByLabelText("Why not"), { target: { value: "Left the project" } });
    expect(screen.getByRole("button", { name: "Close promise" })).toHaveProperty("disabled", false);
  });

  it("adds one for a person already hired only when it is complete", async () => {
    open({ employee: { id: "E1226001", name: "Asha Rao", joinedOn: "2026-06-20", canAdd: true } });
    fireEvent.click(await screen.findByRole("button", { name: "Save promise" }));
    expect(screen.getByRole("alert").textContent).toContain("kind of promise");
    expect(api.post).not.toHaveBeenCalled();
  });
});

describe("due card", () => {
  it("names what needs a decision", async () => {
    render(<PromisesDueCard />);
    expect(await screen.findByText("1 promise made at joining needs a decision")).toBeTruthy();
  });
  it("stays off the dashboards when nothing is due", async () => {
    api.get.mockResolvedValue(answer([], { open: 4, due: 0, overdue: 0 }));
    const { container } = render(<PromisesDueCard isHiddenWhenNothingDue />);
    await waitFor(() => expect(api.get).toHaveBeenCalled());
    expect(container.innerHTML).toBe("");
  });
});

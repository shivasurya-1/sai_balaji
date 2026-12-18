// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { BranchHistoryRow } from "@/types/branchTransfer";
import type { Employee } from "../_data";

// The REAL modal and history list; the data hooks, API calls and the prompt dialog are stubs.
const ROWS: BranchHistoryRow[] = [
  { id: "h2", branch_id: 2, branch_name: "Pune", effective_from: "2026-11-01", effective_to: null, action_id: "a2" },
  { id: "h1", branch_id: 1, branch_name: "Mumbai", effective_from: "2024-01-01", effective_to: "2026-10-31", action_id: null },
];
const transferBranch = vi.fn();
const reverseBranchTransfer = vi.fn();
const promptDialog = vi.fn();
vi.mock("@/hooks/useBranchTransfer", () => ({
  useBranchHistory: () => ({ data: { count: 2, page: 1, page_size: 20, total_pages: 1, results: ROWS }, loading: false, error: null, refetch: vi.fn() }),
  useActiveBranches: () => ({ branches: [{ id: 1, branch_name: "Mumbai" }, { id: 2, branch_name: "Pune" }, { id: 3, branch_name: "Nashik" }], loading: false }),
  transferBranch: (...args: unknown[]) => transferBranch(...args),
  reverseBranchTransfer: (...args: unknown[]) => reverseBranchTransfer(...args),
}));
vi.mock("@/components/DialogProvider", () => ({ promptDialog: (...args: unknown[]) => promptDialog(...args) }));
vi.mock("@/lib/orgMove", () => ({ todayIsoDate: () => "2026-12-18" }));

import BranchTransferModal from "./BranchTransferModal";

// Only the fields the modal reads; the rest of Employee is irrelevant here.
const EMPLOYEE = { id: "E1124002", uuid: "u-1", email: "test.person@example.com", location: "Pune" } as Employee;

function renderModal(onChanged = vi.fn()) {
  render(<BranchTransferModal employee={EMPLOYEE} onClose={vi.fn()} onChanged={onChanged} />);
  return onChanged;
}

beforeEach(() => { transferBranch.mockReset(); reverseBranchTransfer.mockReset(); promptDialog.mockReset(); });
afterEach(() => cleanup());

describe("BranchTransferModal", () => {
  it("shows the current branch, offers only the other branches and lists the history", () => {
    renderModal();
    expect((screen.getByLabelText("Current branch") as HTMLInputElement).value).toBe("Pune");
    const options = Array.from((screen.getByLabelText(/New branch/) as HTMLSelectElement).options).map(option => option.text);
    expect(options).toEqual(["Choose a branch", "Mumbai", "Nashik"]);
    expect(screen.getByText("Mumbai", { selector: ".t1" })).toBeTruthy();
    expect(screen.getByText(/Fingerprints must be enrolled/)).toBeTruthy();
  });

  it("requires a reason before posting", () => {
    renderModal();
    fireEvent.change(screen.getByLabelText(/New branch/), { target: { value: "3" } });
    fireEvent.click(screen.getByRole("button", { name: "Transfer" }));
    expect(screen.getByRole("alert").textContent).toBe("Enter a reason for the transfer.");
    expect(transferBranch).not.toHaveBeenCalled();
  });

  it("posts the branch, today's date and the reason", async () => {
    transferBranch.mockResolvedValue(undefined);
    const onChanged = renderModal();
    fireEvent.change(screen.getByLabelText(/New branch/), { target: { value: "3" } });
    fireEvent.change(screen.getByLabelText(/Reason/), { target: { value: "  New site opened  " } });
    fireEvent.click(screen.getByRole("button", { name: "Transfer" }));
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
    expect(transferBranch).toHaveBeenCalledWith("E1124002", { branch: 3, effective_date: "2026-12-18", reason: "New site opened" });
  });

  it("shows the server's refusal inline", async () => {
    transferBranch.mockRejectedValue(new Error("The last transfer starts on 01 Nov 2026; a new one must start after it."));
    renderModal();
    fireEvent.change(screen.getByLabelText(/New branch/), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText(/Reason/), { target: { value: "Back to Mumbai" } });
    fireEvent.click(screen.getByRole("button", { name: "Transfer" }));
    expect((await screen.findByRole("alert")).textContent).toMatch(/must start after it/);
  });

  it("undoes only the latest transfer, after asking why", async () => {
    promptDialog.mockResolvedValue("Entered by mistake");
    reverseBranchTransfer.mockResolvedValue(undefined);
    const onChanged = renderModal();
    const undoButtons = screen.getAllByRole("button", { name: "Undo" });
    expect(undoButtons).toHaveLength(1);
    fireEvent.click(undoButtons[0]);
    await waitFor(() => expect(reverseBranchTransfer).toHaveBeenCalledWith("E1124002", "a2", "Entered by mistake"));
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
  });

  it("does not undo when the prompt is cancelled", async () => {
    promptDialog.mockResolvedValue(null);
    renderModal();
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    await waitFor(() => expect(promptDialog).toHaveBeenCalled());
    expect(reverseBranchTransfer).not.toHaveBeenCalled();
  });
});

// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

const post = vi.hoisted(() => vi.fn());
vi.mock("@/lib/clientApi", () => ({ default: { post } }));
vi.mock("@/components/ToastProvider", () => ({ useToast: () => ({ showToast: vi.fn() }) }));

import type { Project, WorkersImportCheck } from "@/types/projects";
import WorkersImportModal from "./WorkersImportModal";

const PROJECT = { id: "p1", name: "Test Site" } as Project;   // the window reads only the id and name
const GOOD: WorkersImportCheck = {
  total_rows: 2, to_assign: 1, already_here: 1, errors: [],
  rows: [
    { employee_code: "W-1", employee_name: "Test One", effective_from: "2026-12-17", action: "move", moves_from: "Old Site" },
    { employee_code: "W-2", employee_name: "Test Two", effective_from: "2026-12-01", action: "already_here", moves_from: "" },
  ],
};
const onImported = vi.fn();
const assignButton = () => screen.getByRole("button", { name: /^Assign/ }) as HTMLButtonElement;

function choose(name = "filled.xlsx") {
  const input = document.querySelector("input[type=file]") as HTMLInputElement;   // the window has one file input
  fireEvent.change(input, { target: { files: [new File(["x"], name)] } });
}

beforeEach(() => {
  post.mockReset();
  onImported.mockReset();
  render(<WorkersImportModal project={PROJECT} onClose={vi.fn()} onImported={onImported} />);
});
afterEach(cleanup);

describe("importing workers from Excel", () => {
  it("checks the file first, shows what will happen, and saves only on confirm", async () => {
    post.mockResolvedValue({ data: { message: "1 worker(s) assigned.", data: GOOD } });
    expect(assignButton().disabled).toBe(true);
    choose();
    expect(await screen.findByText("Moves from Old Site")).toBeTruthy();
    expect(screen.getByText("Already here, no change")).toBeTruthy();
    expect(post).toHaveBeenCalledTimes(1);
    expect(post.mock.calls[0][2]).toEqual({ params: { dry_run: 1 } });
    fireEvent.click(assignButton());
    await waitFor(() => expect(onImported).toHaveBeenCalled());
    expect(post.mock.calls[1][2]).toBeUndefined();
  });

  it("lists the rows to fix and does not allow the import", async () => {
    const errors = [{ row: 4, employee_code: "X", error: "No active employee with this ID." }];
    post.mockResolvedValue({ data: { message: "", data: { ...GOOD, errors } } });
    choose();
    expect(await screen.findByText(/Row 4/)).toBeTruthy();
    expect(assignButton().disabled).toBe(true);
  });

  it("refuses a file that is not Excel without sending it", () => {
    choose("list.pdf");
    expect(screen.getByRole("alert")).toBeTruthy();
    expect(post).not.toHaveBeenCalled();
  });
});

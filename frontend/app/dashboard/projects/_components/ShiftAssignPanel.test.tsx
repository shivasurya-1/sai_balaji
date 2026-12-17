// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

const assignShift = vi.hoisted(() => vi.fn());
vi.mock("@/hooks/useProjectShifts", () => ({ assignShift }));
vi.mock("@/components/ToastProvider", () => ({ useToast: () => ({ showToast: vi.fn() }) }));

import type { ShiftAvailability } from "@/types/projectShifts";
import ShiftAssignPanel from "./ShiftAssignPanel";

const AVAILABILITY: ShiftAvailability = {
  date: "2026-12-16",
  shifts: [{ id: "s1", name: "day", start_time: "09:00", end_time: "18:00", workers_needed: 10, workers: [], available: 0, short_by: 10 }],
  not_on_a_shift: [{ id: "w1", name: "Test Worker", code: "W1", status: "" }],
};
const onAssigned = vi.fn();
const button = () => screen.getByRole("button", { name: "Assign" }) as HTMLButtonElement;

beforeEach(() => { assignShift.mockReset(); onAssigned.mockReset(); });
afterEach(cleanup);

describe("moving workers to a shift", () => {
  it("says what is missing until a worker and a shift are chosen, then assigns from the chosen day", async () => {
    assignShift.mockResolvedValue(undefined);
    render(<ShiftAssignPanel day="2026-12-16" availability={AVAILABILITY} onAssigned={onAssigned} />);
    expect(button().disabled).toBe(true);
    expect(screen.getByText("Tick at least one worker.")).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox"));
    expect(screen.getByText("Choose a shift.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Shift"), { target: { value: "s1" } });
    fireEvent.click(button());
    await waitFor(() => expect(onAssigned).toHaveBeenCalled());
    expect(assignShift).toHaveBeenCalledWith("s1", ["w1"], "2026-12-16");
  });

  it("shows the server's reason when it refuses", async () => {
    assignShift.mockRejectedValue({ response: { data: { message: "Test Worker is on the Night shift from 20 Dec 2026." } } });
    render(<ShiftAssignPanel day="2026-12-16" availability={AVAILABILITY} onAssigned={onAssigned} />);
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.change(screen.getByLabelText("Shift"), { target: { value: "s1" } });
    fireEvent.click(button());
    expect((await screen.findByRole("alert")).textContent).toContain("Night shift");
    expect(onAssigned).not.toHaveBeenCalled();
  });
});

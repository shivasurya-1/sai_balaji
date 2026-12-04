// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import CycleLive from "@/components/reviews/CycleLive";
import ResultCard from "@/components/reviews/ResultCard";
import type { CycleData, EmployeeResult } from "@/types/reviewCycle";

afterEach(cleanup);

const result: EmployeeResult = {
  id: "case-1", number: "REV-2026-0001", title: "Annual review 2026", case_type: "cycle", period: { start: "2026-01-01", end: "2026-12-31" },
  outcome: "recorded", outcome_label: "Recorded", rating: 4, rating_label: "Exceeds expectations", note: "Strong year on site.",
  effective_date: null, new_ctc: null, new_position: null, shared_at: "2026-12-04T10:00:00Z", acknowledged_at: null,
};

function cycle(status: CycleData["status"]): CycleData {
  return {
    id: "cy-1", name: "Annual 2026", status, status_label: status, period_start: "2026-01-01", period_end: "2026-12-31", due_date: null,
    exclude_probation: true, exclude_on_notice: true, joined_before: null, status_reason: "",
    progress: { total: 4, open: 2, decided: 1, closed: 1 }, rules: [],
  };
}

describe("The employee's shared result", () => {
  it("shows the rating and note and asks for an acknowledgement until it is read", () => {
    render(<ResultCard result={result} onChanged={() => undefined} />);
    expect(screen.getByText(/4\/5/)).toBeTruthy();
    expect(screen.getByText("Strong year on site.")).toBeTruthy();
    expect(screen.getByRole("button", { name: /I have read this/ })).toBeTruthy();
  });

  it("hides the acknowledge button once read", () => {
    render(<ResultCard result={{ ...result, acknowledged_at: "2026-12-05T09:00:00Z" }} onChanged={() => undefined} />);
    expect(screen.queryByRole("button", { name: /I have read this/ })).toBeNull();
  });
});

describe("A launched cycle's controls", () => {
  it("offers pause, stop and close while live, but not resume", () => {
    render(<CycleLive cycle={cycle("live")} onChanged={() => undefined} />);
    const names = screen.getAllByRole("button").map(button => button.textContent?.trim());
    expect(names).toEqual(["Pause", "Stop", "Close"]);
  });

  it("offers resume once paused, and nothing once closed", () => {
    render(<CycleLive cycle={cycle("paused")} onChanged={() => undefined} />);
    expect(screen.getByRole("button", { name: /Resume/ })).toBeTruthy();
    cleanup();
    render(<CycleLive cycle={cycle("closed")} onChanged={() => undefined} />);
    expect(screen.queryAllByRole("button")).toEqual([]);
  });
});

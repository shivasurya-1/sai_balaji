// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { act, cleanup, render, renderHook, screen } from "@testing-library/react";
import CaseStatusChip from "@/components/reviews/CaseStatusChip";
import { useWhatNextForm } from "@/hooks/useWhatNextForm";
import { notificationRoute } from "@/lib/notificationRoutes";
import type { CaseSummary } from "@/types/reviewCase";

afterEach(cleanup);

const manager = { id: "u-manager", name: "Shreya Rao", role: "reporting_manager" as const, roleLabel: "Reporting manager" };

describe("Admin's what-next form", () => {
  it("starts with nobody chosen, nothing shown and 5 days to answer", () => {
    const { result } = renderHook(() => useWhatNextForm());
    expect(result.current.people).toEqual([]);
    expect(result.current.body).toEqual([]);
    expect(result.current.isReady).toBe(false);
    expect(result.current.days).toBe(5);
  });

  it("sends exactly the inputs Admin ticked, and marks which names are hidden", () => {
    const { result } = renderHook(() => useWhatNextForm());
    act(() => result.current.togglePerson(manager));
    act(() => result.current.toggleShown("input-kavya"));
    act(() => result.current.toggleShown("input-peer"));
    act(() => result.current.toggleHideName("input-peer"));
    const [body] = result.current.body;
    expect(body.person).toBe("u-manager");
    expect(body.share_ids.sort()).toEqual(["input-kavya", "input-peer"]);
    expect(body.hide_author_ids).toEqual(["input-peer"]);
    expect(result.current.isReady).toBe(true);
  });

  it("unticking an input takes it (and its hidden name) out again", () => {
    const { result } = renderHook(() => useWhatNextForm());
    act(() => result.current.togglePerson(manager));
    act(() => result.current.toggleShown("input-kavya"));
    act(() => result.current.toggleHideName("input-kavya"));
    act(() => result.current.toggleShown("input-kavya"));
    expect(result.current.body[0].share_ids).toEqual([]);
    expect(result.current.body[0].hide_author_ids).toEqual([]);
  });

  it("asks several people together, each with the same choices", () => {
    const { result } = renderHook(() => useWhatNextForm());
    act(() => result.current.togglePerson(manager));
    act(() => result.current.togglePerson({ id: "u-branch", name: "Rahul Pawar", role: "branch_admin", roleLabel: "Branch admin" }));
    expect(result.current.body.map(item => item.person)).toEqual(["u-manager", "u-branch"]);
    expect(new Set(result.current.body.map(item => item.due_date)).size).toBe(1);
  });
});

describe("review alerts", () => {
  it("open the review they are about", () => {
    const id = "473d1f1e-a07c-4898-ab6a-b7a69b90c20d";
    expect(notificationRoute({ module: "performance", reference_id: id })).toBe(`/dashboard/reviews/${id}`);
    expect(notificationRoute({ module: "performance", reference_id: "" })).toBe("/dashboard/reviews");
  });
});

describe("review status", () => {
  const base: CaseSummary = {
    id: "c1", number: "REV-2026-0001", case_type: "general", type_label: "Individual review", title: "Review", status: "open",
    due_date: null, created_at: "2026-12-03T10:00:00Z", opened_by: "Admin",
    employee: { id: "e1", name: "Kavya Hegde", employee_id: "SB-BLR003", designation: "", branch: "", department: "" },
    waiting: 2, received: 1, needs_next_step: false,
  };

  it("is said in words", () => {
    const { rerender } = render(<CaseStatusChip item={base} />);
    expect(screen.getByText(/Waiting on 2/)).toBeTruthy();
    rerender(<CaseStatusChip item={{ ...base, waiting: 0, needs_next_step: true }} />);
    expect(screen.getByText(/Your next step/)).toBeTruthy();
    rerender(<CaseStatusChip item={{ ...base, status: "decided" }} />);
    expect(screen.getByText(/Decided/)).toBeTruthy();
  });
});

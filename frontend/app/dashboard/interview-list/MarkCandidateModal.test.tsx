// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

const { api, feedback } = vi.hoisted(() => ({
  api: {
    get: vi.fn((url: string) => Promise.resolve({
      data: {
        data: url.includes("template")
          ? { results: { recruitment: [{ id: 1, name: "candidate_selected", display_name: "Candidate selected", subject: "Welcome", body: "Hi", available_variables: [], is_active: true }] } }
          : { company_name: "Example Co" },
      },
    })),
    post: vi.fn((..._args: unknown[]) => Promise.resolve({ data: { data: { context: {} } } })),
    patch: vi.fn((..._args: unknown[]) => Promise.resolve({ data: { data: { id: 7 } } })),
  },
  feedback: { count: 0 },
}));
vi.mock("@/lib/clientApi", () => ({ default: api }));
vi.mock("@/hooks/useFetch", () => ({
  useFetch: () => ({ data: { summary: { count: feedback.count } }, loading: false, error: null, refetch: vi.fn() }),
}));

import { MarkCandidateModal } from "./MarkCandidateModal";
import type { Candidate } from "./_data";

afterEach(() => { cleanup(); api.patch.mockClear(); });

const CANDIDATE = { id: 7, name: "Asha Rao", email: "asha@example.com", position_applied: "Engineer", interview_mode: "video_call" } as unknown as Candidate;   // only these fields are read

async function openSelect() {
  render(<MarkCandidateModal candidate={CANDIDATE} targetStatus="selected" onClose={vi.fn()} onConfirmed={vi.fn()} />);
  const confirm = screen.getByRole("button", { name: /Confirm & Send Email/ }) as HTMLButtonElement;
  await waitFor(() => expect(screen.getByText("Candidate selected")).toBeTruthy());   // template loaded
  return { confirm, remarks: screen.getByPlaceholderText("Add interview notes…") };
}

describe("MarkCandidateModal: remarks when selecting", () => {
  it("requires remarks when no interviewer feedback exists, and sends them", async () => {
    feedback.count = 0;
    const { confirm, remarks } = await openSelect();
    expect(screen.getByText(/saved as the interview feedback/)).toBeTruthy();
    expect(confirm.disabled).toBe(true);
    fireEvent.change(remarks, { target: { value: "Strong fundamentals, good fit." } });
    expect(confirm.disabled).toBe(false);
    fireEvent.click(confirm);
    await waitFor(() => expect(api.patch).toHaveBeenCalled());
    expect(api.patch.mock.calls[0][1]).toEqual({ status: "selected", remarks: "Strong fundamentals, good fit." });
  });

  it("keeps remarks optional once an interviewer has submitted feedback", async () => {
    feedback.count = 1;
    const { confirm } = await openSelect();
    expect(screen.getByText("(optional)")).toBeTruthy();
    expect(confirm.disabled).toBe(false);
  });
});

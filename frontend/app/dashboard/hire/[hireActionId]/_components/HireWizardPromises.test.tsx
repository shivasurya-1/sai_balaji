// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";

// A fake server like the backend's: PATCH merges the sent fields into draft_data, GET answers with what is stored.
const server = vi.hoisted(() => ({ draft: {} as Record<string, unknown> }));

vi.mock("@/lib/clientApi", () => {
  const action = () => ({
    id: "act-1", reason: "new_position", reason_display: "New position", effective_from: "2026-12-18", position: "p1",
    position_title: "Engineer", org_unit_name: "Eng", grade: "L2", employment_type: "Permanent", reserved_employee_id: "10000009",
    status: "draft", draft_data: JSON.parse(JSON.stringify(server.draft)), photo_url: null, created_employee: null,
  });
  return {
    default: {
      get: vi.fn(async (url: string) => {
        if (url.includes("documents")) return { data: { data: [] } };
        if (url.includes("hire-actions")) return { data: { data: action() } };
        if (url.includes("field-config")) return { data: { data: url.includes("education") ? { education: [], experience: [] } : {} } };
        return { data: { data: { results: [], states: [], districts: [], countries: [] } } };
      }),
      patch: vi.fn(async (_url: string, body: Record<string, unknown>) => {
        server.draft = { ...server.draft, ...body };
        return { data: { data: action() } };
      }),
      post: vi.fn(async () => ({ data: { data: {} } })),
      delete: vi.fn(async () => ({ data: {} })),
    },
  };
});
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

import HireWizardClient from "./HireWizardClient";
import { ToastProvider } from "@/components/ToastProvider";

afterEach(() => { cleanup(); server.draft = {}; });

async function openReview() {
  render(<ToastProvider><HireWizardClient hireActionId="act-1" onClose={() => {}} onHired={() => {}} /></ToastProvider>);
  // The step itself comes before the "still to fill in" rows, which name the step too.
  fireEvent.click((await screen.findAllByRole("button", { name: /Review/i }))[0]);
  return screen.findByRole("region", { name: "Promises made at joining" });
}
const PROMISE = { id: "p-1", kind: "pay_rise", details: "Raise to 30,000 a month", months: "6" };

describe("Hire wizard: promises made at joining", () => {
  it("saves a promise with the number of months typed, and shows the date it is due", async () => {
    const section = await openReview();
    fireEvent.click(within(section).getByRole("button", { name: /Add promise/i }));
    fireEvent.change(within(section).getByLabelText("Promise"), { target: { value: "pay_rise" } });
    fireEvent.change(within(section).getByLabelText("What was promised"), { target: { value: PROMISE.details } });
    fireEvent.change(within(section).getByLabelText("After how many months"), { target: { value: "6" } });
    expect(within(section).getByText("18-06-2027")).toBeTruthy();
    await waitFor(() => expect(server.draft.joining_promises).toMatchObject([{ kind: "pay_rise", details: PROMISE.details, months: "6" }]), { timeout: 4000 });
  });

  it("shows the promises of a reopened draft and saves a removal", async () => {
    server.draft = { joining_promises: [PROMISE] };
    const section = await openReview();
    expect(within(section).getByLabelText("What was promised")).toHaveProperty("value", PROMISE.details);
    fireEvent.click(within(section).getByRole("button", { name: "Remove promise 1" }));
    await waitFor(() => expect(server.draft.joining_promises).toEqual([]), { timeout: 4000 });
  });

  it("lists a half filled promise among what stops the hire", async () => {
    server.draft = { joining_promises: [{ ...PROMISE, months: "" }] };
    await openReview();
    expect(screen.getAllByText(/Enter after how many months it is due/).length).toBeGreaterThan(0);
  });
});

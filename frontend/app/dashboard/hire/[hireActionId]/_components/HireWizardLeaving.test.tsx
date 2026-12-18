// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";

// A fake server that behaves like the backend's draft endpoints, including a partly refused save (400 that still stores the rest).
const server = vi.hoisted(() => ({
  draft: {} as Record<string, unknown>, patches: [] as Array<Record<string, unknown>>, deleted: [] as string[],
  refuse: {} as Record<string, string>, warnings: [] as Array<{ field: string; severity: string; message: string }>, isOffline: false, isGone: false,
}));
vi.mock("@/lib/clientApi", () => {
  const action = () => ({
    id: "act-1", reason: "new_position", reason_display: "New position", effective_from: "2026-11-18", position: "p1", position_title: "Engineer",
    org_unit_name: "Eng", grade: "L2", employment_type: "Permanent", reserved_employee_id: "E1126001", status: "draft",
    draft_data: JSON.parse(JSON.stringify(server.draft)), photo_url: null, created_employee: null, warnings: server.warnings,
  });
  const gone = { message: "Hire action not found or already completed.", status: 404, response: { status: 404, data: { message: "Hire action not found or already completed." } } };
  return {
    default: {
      get: vi.fn(async (url: string) => {
        if (url.includes("documents")) { if (server.isGone) throw gone; return { data: { data: [] } }; }
        if (url.includes("hire-actions")) return { data: { data: action() } };
        if (url.includes("field-config")) return { data: { data: url.includes("education") ? { education: [], experience: [] } : {} } };
        return { data: { data: { results: [], states: [], districts: [], countries: [] } } };
      }),
      patch: vi.fn(async (_url: string, body: Record<string, unknown>) => {
        server.patches.push(body);
        if (server.isOffline) throw { message: "Network Error" };
        const refused = Object.fromEntries(Object.entries(server.refuse).filter(([field]) => field in body));
        const kept = Object.fromEntries(Object.entries(body).filter(([field]) => !(field in refused)));
        server.draft = { ...server.draft, ...kept };
        const [first] = Object.values(refused);
        if (first) throw { message: first, status: 400, response: { status: 400, data: { message: first, data: { ...refused, saved_fields: Object.keys(kept), warnings: [] } } } };
        return { data: { data: action() } };
      }),
      post: vi.fn(async () => ({ data: { data: {} } })),
      delete: vi.fn(async (url: string) => { server.deleted.push(url); return { data: {} }; }),
    },
  };
});
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }), usePathname: () => "/", useSearchParams: () => new URLSearchParams() }));

import HireWizardClient from "./HireWizardClient";
import { ToastProvider } from "@/components/ToastProvider";

const onClose = vi.fn();
beforeEach(() => {
  Object.assign(server, { draft: {}, patches: [], deleted: [], refuse: {}, warnings: [], isOffline: false, isGone: false });
  onClose.mockClear();
  Element.prototype.scrollIntoView = vi.fn();
});
afterEach(cleanup);

async function open(isResumed = false) {
  render(<ToastProvider><HireWizardClient hireActionId="act-1" isResumed={isResumed} onClose={onClose} onHired={() => {}} /></ToastProvider>);
  return screen.findByPlaceholderText("e.g. Rahul");
}
function clickOutside() {
  const overlay = document.querySelector(".modal-overlay");
  if (!overlay) throw new Error("no window is open");
  fireEvent.mouseDown(overlay);
  fireEvent.click(overlay);
}
const leaveDialog = () => screen.findByRole("dialog", { name: "Leave this hire?" });

describe("closing the Hire form", () => {
  it("asks on a click outside, the X and Esc, and Cancel keeps what was typed", async () => {
    const firstName = await open();
    fireEvent.change(firstName, { target: { value: "Asha" } });
    for (const leave of [clickOutside, () => fireEvent.click(screen.getByRole("button", { name: "Close" })), () => fireEvent.keyDown(document, { key: "Escape" })]) {
      leave();
      fireEvent.click(within(await leaveDialog()).getByRole("button", { name: "Cancel" }));
      await waitFor(() => expect(screen.queryByRole("dialog", { name: "Leave this hire?" })).toBeNull());
    }
    expect(onClose).not.toHaveBeenCalled();
    expect(firstName).toHaveProperty("value", "Asha");
  });

  it("Save as draft stores the last thing typed, then closes", async () => {
    fireEvent.change(await open(), { target: { value: "Asha" } });
    clickOutside();
    fireEvent.click(within(await leaveDialog()).getByRole("button", { name: "Save as draft" }));
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
    expect(server.draft.first_name).toBe("Asha");
    expect(server.deleted).toEqual([]);
  });

  it("Discard deletes the draft and saves nothing to it afterwards", async () => {
    fireEvent.change(await open(), { target: { value: "Asha" } });
    clickOutside();
    const dialog = await leaveDialog();
    fireEvent.click(within(dialog).getByRole("button", { name: "Discard" }));
    const sentBefore = server.patches.length;
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
    cleanup();
    await new Promise(resolve => setTimeout(resolve, 600));   // longer than the autosave wait
    expect(server.deleted).toHaveLength(1);
    expect(server.patches).toHaveLength(sentBefore);
  });

  it("does not ask when a draft reopened from Drafts was not touched, and asks once it was", async () => {
    server.draft = { first_name: "Asha", last_name: "Rao", display_name: "Asha Rao" };
    const firstName = await open(true);
    clickOutside();
    expect(onClose).toHaveBeenCalledTimes(1);
    onClose.mockClear();
    fireEvent.change(firstName, { target: { value: "Ashaa" } });
    clickOutside();
    expect(within(await leaveDialog()).getByText(/including what was saved earlier/)).toBeTruthy();
    expect(onClose).not.toHaveBeenCalled();
  });
});

describe("a reopened draft", () => {
  it("saves what is typed over the old values, on every step", async () => {
    server.draft = { first_name: "Asha", last_name: "Rao", email: "old@example.com", branch: "Main", current_address: "Old street", pan_number: "ABCDE1234F" };
    const firstName = await open(true);
    fireEvent.change(firstName, { target: { value: "Meera" } });
    fireEvent.change(screen.getByPlaceholderText("name@example.com"), { target: { value: "new@example.com" } });
    await waitFor(() => expect(server.draft).toMatchObject({ first_name: "Meera", email: "new@example.com" }), { timeout: 3000 });
    fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
    await screen.findByText(/Draft saved/);
    expect(server.draft).toMatchObject({ first_name: "Meera", last_name: "Rao", email: "new@example.com", branch: "Main", pan_number: "ABCDE1234F" });
  });
});

describe("what the server refuses is explained", () => {
  it("names the field, and goes to it from another step", async () => {
    await open();
    server.warnings = [{ field: "email", severity: "error", message: "This email already belongs to E1124002 (active). Enter a different email." }];
    fireEvent.change(screen.getByPlaceholderText("name@example.com"), { target: { value: "asha@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: /Reporting line, work setup, pay/ }));
    const link = await screen.findByRole("button", { name: /already belongs to E1124002.*Step 1: Personal identity/ });
    fireEvent.click(link);
    const email = await screen.findByPlaceholderText("name@example.com");
    await waitFor(() => expect(document.activeElement).toBe(email));
  });

  it("does not complain about a number still being typed, but checks it on leaving the field", async () => {
    await open();
    server.refuse = { phone: "Enter a valid 10-digit mobile number." };
    const phone = document.querySelector<HTMLInputElement>('[data-hw-field="phone"] input');
    if (!phone) throw new Error("no mobile box");
    phone.focus();
    fireEvent.change(phone, { target: { value: "98765" } });
    await new Promise(resolve => setTimeout(resolve, 700));
    expect(screen.queryByText(/needs correcting/)).toBeNull();
    fireEvent.focusOut(phone);
    expect(await screen.findByText("1 entry needs correcting")).toBeTruthy();
  });

  it("keeps a value changed back after a partly refused save", async () => {
    server.draft = { first_name: "Asha" };
    const firstName = await open(true);
    server.refuse = { phone: "Enter a valid 10-digit mobile number." };
    const phone = document.querySelector<HTMLInputElement>('[data-hw-field="phone"] input');
    if (!phone) throw new Error("no mobile box");
    fireEvent.change(phone, { target: { value: "98765" } });
    fireEvent.change(firstName, { target: { value: "Wrong" } });
    await waitFor(() => expect(server.draft.first_name).toBe("Wrong"), { timeout: 3000 });
    await screen.findByText("1 entry needs correcting");
    fireEvent.change(firstName, { target: { value: "Asha" } });
    await waitFor(() => expect(server.draft.first_name).toBe("Asha"), { timeout: 3000 });
  });

  it("says nothing was saved when the server cannot be reached, and Retry sends it again", async () => {
    const firstName = await open();
    server.isOffline = true;
    fireEvent.change(firstName, { target: { value: "Asha" } });
    expect(await screen.findByText("Your latest changes are not saved", undefined, { timeout: 3000 })).toBeTruthy();
    server.isOffline = false;
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(server.draft.first_name).toBe("Asha"), { timeout: 3000 });
  });

  it("says a discarded draft is gone instead of opening it empty", async () => {
    server.isGone = true;
    render(<ToastProvider><HireWizardClient hireActionId="act-1" isResumed onClose={onClose} onHired={() => {}} /></ToastProvider>);
    expect(await screen.findByText("This hire could not be opened")).toBeTruthy();
    expect(screen.getByText(/no longer open/)).toBeTruthy();
  });
});

describe("missing fields", () => {
  it("are not red until the step was tried, and the Review step links each one to its field", async () => {
    await open();
    expect(document.querySelectorAll(".step-req:not(.is-todo)")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: /^.*Confirm and hire/ }));
    const pan = await screen.findByRole("button", { name: "PAN is required." });
    expect(document.querySelectorAll(".step-req:not(.is-todo)").length).toBeGreaterThan(0);
    fireEvent.click(pan);
    await waitFor(() => expect(document.activeElement?.closest("[data-hw-field]")?.getAttribute("data-hw-field")).toBe("pan_number"));
  });
});

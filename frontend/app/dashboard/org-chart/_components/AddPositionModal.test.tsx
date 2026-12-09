// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { OrgUnit } from "@/types/orgStructure";

const { post } = vi.hoisted(() => ({
  post: vi.fn((..._args: unknown[]) => Promise.resolve({ data: { data: { id: "p1" } } })),
}));
vi.mock("@/lib/clientApi", () => ({ default: { post } }));
vi.mock("@/hooks/useFetch", () => ({
  useFetch: () => ({
    data: [
      { id: "d1", code: "SITE_ENGINEER", name: "Site Engineer", is_active: true },
      { id: "d2", code: "OLD", name: "Old Title", is_active: false },
    ],
    loading: false, error: null, refetch: vi.fn(),
  }),
}));
// A plain <select> stands in for the searchable dropdown so the test can pick an option.
vi.mock("@/components/SearchableSelect", () => ({
  default: ({ value, onChange, options, placeholder }: { value: string; onChange: (v: string) => void; options: { value: string; label: string }[]; placeholder?: string }) => (
    <select aria-label={placeholder} value={value} onChange={e => onChange(e.target.value)}>
      {options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>
  ),
}));

import AddPositionModal from "./AddPositionModal";

afterEach(() => { cleanup(); post.mockClear(); });

const UNIT = { id: "u1", name: "Engineering" } as unknown as OrgUnit;   // only id and name are read by the modal

function renderModal() {
  render(<AddPositionModal unit={UNIT} jobs={[]} branches={[]} hasChief onClose={vi.fn()} onCreated={vi.fn()} />);
  return screen.getByLabelText("None — use the job template or title") as HTMLSelectElement;   // the designation dropdown
}

describe("AddPositionModal: the seat picks a designation", () => {
  it("offers active designations only", () => {
    const select = renderModal();
    const labels = Array.from(select.options).map(option => option.textContent);
    expect(labels).toEqual(["None", "Site Engineer"]);
  });

  it("fills an empty title from the designation and sends it", async () => {
    const select = renderModal();
    fireEvent.change(select, { target: { value: "d1" } });
    expect((screen.getByPlaceholderText("e.g. Senior ABAP Consultant") as HTMLInputElement).value).toBe("Site Engineer");
    fireEvent.click(screen.getByRole("button", { name: "Create position" }));
    await waitFor(() => expect(post).toHaveBeenCalled());
    expect(post.mock.calls[0][1]).toEqual(expect.objectContaining({ designation_ref: "d1", title: "Site Engineer" }));
  });
});

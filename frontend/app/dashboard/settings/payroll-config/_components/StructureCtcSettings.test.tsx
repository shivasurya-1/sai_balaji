// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { Designation } from "@/types/orgStructure";
import type { SalaryStructure } from "@/types/payroll";

const { put, DESIGNATIONS } = vi.hoisted(() => ({
  put: vi.fn((..._args: unknown[]) => Promise.resolve({ data: {} })),
  DESIGNATIONS: [
    { id: "d1", code: "SITE_ENGINEER", name: "Site Engineer", is_active: true },
    { id: "d2", code: "SUPERVISOR", name: "Supervisor", is_active: true },
    { id: "d3", code: "OLD", name: "Old Title", is_active: false },
  ] satisfies Designation[],
}));
vi.mock("@/lib/clientApi", () => ({ default: { put } }));
vi.mock("@/hooks/useFetch", () => ({ useFetch: () => ({ data: DESIGNATIONS, loading: false, error: null, refetch: vi.fn() }) }));

import StructureCtcSettings from "./StructureCtcSettings";
import { designationNameOptions } from "@/hooks/useDesignations";

afterEach(() => { cleanup(); put.mockClear(); });

const STRUCTURE = {
  id: "s1", name: "Staff", ctc_includes_employer_pf: false, employer_esi_in_ctc: false, designations: ["Supervisor", "Retired Name"],
} as unknown as SalaryStructure;   // only the fields this panel reads are needed here

describe("designationNameOptions", () => {
  it("offers active designations and keeps names already chosen", () => {
    expect(designationNameOptions(DESIGNATIONS, ["supervisor", "Gone"])).toEqual(["Site Engineer", "Supervisor", "Gone"]);
  });
});

describe("StructureCtcSettings: designations come from the master list", () => {
  it("lists active designations plus saved ones, not deactivated ones", () => {
    render(<StructureCtcSettings structure={STRUCTURE} onSaved={vi.fn()} />);
    const isTicked = (name: string) => (screen.getByLabelText(name) as HTMLInputElement).checked;   // getByLabelText returns the checkbox input
    expect(isTicked("Site Engineer")).toBe(false);
    expect(isTicked("Supervisor")).toBe(true);
    expect(isTicked("Retired Name")).toBe(true);
    expect(screen.queryByLabelText("Old Title")).toBeNull();
  });

  it("saves the ticked names", async () => {
    render(<StructureCtcSettings structure={STRUCTURE} onSaved={vi.fn()} />);
    fireEvent.click(screen.getByLabelText("Site Engineer"));
    fireEvent.click(screen.getByLabelText("Retired Name"));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(put).toHaveBeenCalled());
    expect(put.mock.calls[0]).toEqual([expect.any(String), expect.objectContaining({ designations: ["Supervisor", "Site Engineer"] })]);
  });
});

// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { PunchLocationsResponse } from "@/types/devices";

// The REAL section; the data hook, the permission lookup and the editor are stubs.
let canEdit = true;
const DATA: PunchLocationsResponse = {
  master_branch: { id: 1, name: "Hyderabad" },
  locations: [{ id: "l1", kind: "project", branch_id: null, project_id: "p1", name: "Delhi Site", code: "DEL-1" }],
  devices: [
    { id: "d1", code: "HYD", name: "Office thumb", match: "master_branch", location: "Hyderabad", is_enrolled: true },
    { id: "d2", code: "DEL", name: "Site thumb", match: "punch_location", location: "Delhi Site", is_enrolled: false },
  ],
};
vi.mock("@/hooks/usePermission", () => ({ usePermission: () => canEdit }));
vi.mock("@/hooks/usePunchLocations", () => ({
  usePunchLocations: () => ({ data: DATA, loading: false, error: null, refetch: vi.fn() }),
  savePunchLocations: vi.fn(),
}));
vi.mock("./PunchLocationsEditor", () => ({ default: () => <div>editor</div> }));

import PunchLocationsSection from "./PunchLocationsSection";

beforeEach(() => { canEdit = true; });
afterEach(() => cleanup());

describe("PunchLocationsSection", () => {
  it("shows the master branch, the extra locations and each device with its thumb status", () => {
    render(<PunchLocationsSection employeeUuid="u1" />);
    expect(screen.getByText("Hyderabad")).toBeTruthy();
    expect(screen.getByText("Delhi Site (DEL-1)")).toBeTruthy();
    expect(screen.getByText(/Site thumb · Delhi Site · Extra location · thumb not registered/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Edit punch locations" }));
    expect(screen.getByText("editor")).toBeTruthy();
  });

  it("offers no edit without employees.edit", () => {
    canEdit = false;
    render(<PunchLocationsSection employeeUuid="u1" />);
    expect(screen.queryByRole("button", { name: "Edit punch locations" })).toBeNull();
  });
});

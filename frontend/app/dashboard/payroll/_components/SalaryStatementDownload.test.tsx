// @vitest-environment jsdom
// The run wizard's "Download salary sheet (Excel)": fetches the cycle's statement as a blob through the signed-in client
// and saves it under the server's filename; a refusal shows the server's message.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API } from "@/lib/api/endpoints";

const api = vi.hoisted(() => ({ get: vi.fn() }));
const saved = vi.hoisted(() => ({ downloadBlob: vi.fn() }));

vi.mock("@/lib/clientApi", () => ({ default: { get: api.get, post: vi.fn() } }));
vi.mock("@/lib/downloadBlob", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/downloadBlob")>()),
  downloadBlob: saved.downloadBlob,
}));

import SalaryStatementDownload from "./SalaryStatementDownload";

beforeEach(() => { api.get.mockReset(); saved.downloadBlob.mockReset(); });
afterEach(() => cleanup());

describe("SalaryStatementDownload", () => {
  it("downloads the cycle's salary sheet as a blob", async () => {
    const blob = new Blob(["xlsx"]);
    api.get.mockResolvedValue({ data: blob, headers: { "content-disposition": 'attachment; filename="Salary_Statement_12-2026_HO.xlsx"' } });
    render(<SalaryStatementDownload cycleId="cycle-1" />);
    expect(screen.getByText(/go back to Earn\. & Deduct\./)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Download salary sheet \(Excel\)/ }));
    await waitFor(() => expect(saved.downloadBlob).toHaveBeenCalledWith(blob, "Salary_Statement_12-2026_HO.xlsx"));
    expect(api.get).toHaveBeenCalledWith(API.payroll.cycleSalaryStatement("cycle-1"), { responseType: "blob" });
  });

  it("shows the server's reason when the download is refused", async () => {
    api.get.mockRejectedValue({ response: { data: { message: "salary sheet is only available after payslips have been generated." } } });
    render(<SalaryStatementDownload cycleId="cycle-1" />);
    fireEvent.click(screen.getByRole("button", { name: /Download salary sheet/ }));
    expect((await screen.findByRole("alert")).textContent).toContain("only available after payslips");
  });

  it("says the run can no longer be recomputed once payslips are dispatched", () => {
    render(<SalaryStatementDownload cycleId="cycle-1" isLocked />);
    expect(screen.getByText(/can no longer be recomputed/)).toBeTruthy();
  });
});

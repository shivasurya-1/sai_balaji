// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { API } from "@/lib/api/endpoints";
import { API_BASE } from "@/lib/config";
import HomePayslipsPanel from "./HomePayslipsPanel";

afterEach(() => cleanup());

const panel = <HomePayslipsPanel payslips={[]} isOnRequest form16FyStartYear={2025} onViewAll={vi.fn()} />;

describe("HomePayslipsPanel: Employment letter", () => {
  it("downloads the employment letter PDF, the same one the Employment tab offers", () => {
    render(panel);
    const letter = screen.getByRole("link", { name: /Employment letter/ });
    expect(letter.getAttribute("href")).toBe(`${API_BASE}${API.employees.myEmploymentLetterPdf}`);
    expect(letter.getAttribute("target")).toBeNull();
  });

  it("does not open a request form or the Document Center for the letter", () => {
    render(panel);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("link", { name: /Employment letter/ }).getAttribute("href")).not.toContain("/dashboard/documents");
  });

  it("downloads Form 16 for the previous financial year, not the Document Center", () => {
    render(panel);
    const form16 = screen.getByRole("link", { name: /Form 16/ });
    expect(form16.getAttribute("href")).toBe(`${API_BASE}${API.payroll.form16Pdf(2025)}`);
    expect(form16.getAttribute("href")).not.toContain("/dashboard/documents");
  });

  it("hides Form 16 when there is no closed financial year yet", () => {
    render(<HomePayslipsPanel payslips={[]} isOnRequest form16FyStartYear={null} onViewAll={vi.fn()} />);
    expect(screen.queryByRole("link", { name: /Form 16/ })).toBeNull();
    expect(screen.getByRole("link", { name: /Employment letter/ })).toBeTruthy();
  });
});

describe("HomePayslipsPanel: payslips on request", () => {
  it("lists the month with a way to ask HR, and shows no amount or download", () => {
    const onViewAll = vi.fn();
    render(<HomePayslipsPanel payslips={[{ cycle_start: "2026-11-21", pay_date: "2026-12-30", net_pay: "50000" }]} isOnRequest form16FyStartYear={null} onViewAll={onViewAll} />);
    expect(screen.queryByText(/50,000/)).toBeNull();
    expect(screen.queryByRole("link", { name: /^Download/ })).toBeNull();
    screen.getByRole("button", { name: "Request payslip" }).click();
    expect(onViewAll).toHaveBeenCalled();
  });
});

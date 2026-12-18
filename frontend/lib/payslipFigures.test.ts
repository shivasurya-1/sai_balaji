import { describe, expect, it } from "vitest";
import type { EmployeePayslip } from "@/types/payroll";
import { payslipFigures } from "./payslipFigures";

// Kiran Goud in the December demo: CTC 30,000, 5 LOP days of 31 (figures from the payroll engine, salary-sheet rule).
const kiran = {
  monthly_ctc: "30000.00", gross_earnings: "27986.00", basic: "16791.00", hra: "5597.00", special_allowance: "0.00",
  other_earnings: { Allowances: 2799, "Other Allowances": 2799 }, other_deductions: {}, total_working_days: 31,
  lop_days: "5.0", lop_deduction: "4513.00", pf_employee: "1690.00", pf_employer: "1690.00", esi_employee: "0.00",
  esi_employer: "0.00", pt_deduction: "200.00", lwf_employee: "0.00", income_tax: "0.00", adjustments_deduction: "0.00",
  net_pay: "21583.00",
} as unknown as EmployeePayslip;   // only the fields payslipFigures reads

describe("payslipFigures", () => {
  it("shows fixed and earned components, each earned amount rounded to the rupee like the sheet", () => {
    const figures = payslipFigures(kiran);
    expect(figures.components.map(c => c.label)).toEqual(["Basic", "HRA", "Allowances", "Other Allowances"]);
    expect(figures.paidDays).toBe(26);
    expect(figures.components.map(c => c.earned)).toEqual([14083, 4694, 2348, 2348]);
    expect(figures.employerShareInCtc).toBe(2014);
  });

  it("earned components add up to earned gross, and earned gross less deductions is the net pay", () => {
    const figures = payslipFigures(kiran);
    expect(figures.components.reduce((sum, c) => sum + c.earned, 0)).toBe(figures.earnedGross);
    expect(figures.earnedGross).toBe(23473);
    expect(figures.deductionTotal).toBe(1890);
    expect(figures.earnedGross - figures.deductionTotal).toBe(21583);
    expect(figures.currentMonthCtc).toBe(23473 + 1690);
  });
});

import { describe, expect, it } from "vitest";
import { buildLoanSchedulePreview } from "./loanPreview";

// The same figures as backend apps/payroll/tests_loan_changes.py (InterestTermsTests), so the preview and the saved plan agree.
const BASE = { principal: 12000, disbursementDate: "2026-12-01", tenureMonths: null, annualRate: 12 };

describe("buildLoanSchedulePreview with a fixed monthly amount", () => {
  it("takes the same amount each month and the rest in the last one, without interest", () => {
    const plan = buildLoanSchedulePreview({ ...BASE, principal: 10000, interestType: "none", annualRate: 0, monthlyInstallment: 3000 });
    expect(plan?.rows.map(row => row.total)).toEqual([3000, 3000, 3000, 1000]);
    expect(plan?.firstDueDate).toBe("2027-01-01");
  });

  it("charges flat interest on the full amount every month", () => {
    const plan = buildLoanSchedulePreview({ ...BASE, interestType: "simple", monthlyInstallment: 2000 });
    expect(plan?.tenureMonths).toBe(7);
    expect(plan?.totalInterest).toBe(840);
    expect(plan?.rows[0]).toMatchObject({ principal: 1880, interest: 120 });
    expect(plan?.rows.at(-1)?.balanceAfter).toBe(0);
  });

  it("charges reducing interest on what is left", () => {
    const plan = buildLoanSchedulePreview({ ...BASE, interestType: "reducing", monthlyInstallment: 4000 });
    expect(plan?.rows.slice(0, 2).map(row => row.interest)).toEqual([120, 81.2]);
    expect(plan?.rows.at(-1)?.balanceAfter).toBe(0);
  });

  it("gives no plan when the amount only covers the interest", () => {
    expect(buildLoanSchedulePreview({ ...BASE, interestType: "reducing", monthlyInstallment: 120 })).toBeNull();
  });

  it("starts on the agreed date", () => {
    const plan = buildLoanSchedulePreview({ ...BASE, interestType: "none", monthlyInstallment: 6000, firstDueDate: "2026-12-20" });
    expect(plan?.rows.map(row => row.dueDate)).toEqual(["2026-12-20", "2027-01-20"]);
  });
});

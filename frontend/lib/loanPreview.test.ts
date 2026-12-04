import { describe, expect, it } from "vitest";
import { addMonthsIso, buildLoanSchedulePreview } from "./loanPreview";

describe("loanPreview", () => {
  it("adds months cleanly and clamps end-of-month dates like dateutil.relativedelta", () => {
    expect(addMonthsIso("2026-01-31", 1)).toBe("2026-02-28");
    expect(addMonthsIso("2026-08-21", 4)).toBe("2026-12-21");
  });

  it("matches backend fixed-instalment schedule with remainder in last EMI", () => {
    const preview = buildLoanSchedulePreview({
      principal: 10000,
      disbursementDate: "2026-08-21",
      interestType: "none",
      annualRate: 0,
      monthlyInstallment: 3000,
      tenureMonths: null,
    });
    expect(preview).not.toBeNull();
    expect(preview?.tenureMonths).toBe(4);
    expect(preview?.rows.map(r => r.total)).toEqual([3000, 3000, 3000, 1000]);
    expect(preview?.firstDueDate).toBe("2026-09-21");
    expect(preview?.lastDueDate).toBe("2026-12-21");
    expect(preview?.rows[3]?.balanceAfter).toBe(0);
  });

  it("calculates simple interest and reducing balance schedules with zero ending balance", () => {
    const simple = buildLoanSchedulePreview({
      principal: 12000,
      disbursementDate: "2026-04-01",
      interestType: "simple",
      annualRate: 10,
      monthlyInstallment: null,
      tenureMonths: 12,
    });
    expect(simple?.totalInterest).toBe(1200);
    expect(simple?.totalPayable).toBe(13200);
    expect(simple?.rows[11]?.balanceAfter).toBe(0);

    const reducing = buildLoanSchedulePreview({
      principal: 12000,
      disbursementDate: "2026-04-01",
      interestType: "reducing",
      annualRate: 12,
      monthlyInstallment: null,
      tenureMonths: 12,
    });
    expect(reducing?.tenureMonths).toBe(12);
    expect(reducing?.totalInterest).toBeGreaterThan(0);
    expect(reducing?.totalInterest).toBeLessThan(1200);
    expect(reducing?.rows[11]?.balanceAfter).toBe(0);
  });
});

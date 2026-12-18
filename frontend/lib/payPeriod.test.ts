import { describe, expect, it } from "vitest";
import { isoDate, periodLabel, shiftedPayPeriod } from "./payPeriod";

describe("shiftedPayPeriod", () => {
  it("matches the owner's examples with an 11-day lead", () => {
    const december = shiftedPayPeriod(12, 2026, 11);
    expect([isoDate(december.start), isoDate(december.end)]).toEqual(["2026-11-20", "2026-12-20"]);
    const february = shiftedPayPeriod(2, 2027, 11);
    expect([isoDate(february.start), isoDate(february.end)]).toEqual(["2027-01-21", "2027-02-17"]);
    const leapFebruary = shiftedPayPeriod(2, 2028, 11);
    expect(isoDate(leapFebruary.end)).toBe("2028-02-18");
    expect(periodLabel(december)).toBe("20 Nov – 20 Dec");
  });

  it("runs periods back to back", () => {
    for (let month = 1; month <= 12; month += 1) {
      const current = shiftedPayPeriod(month, 2027, 11);
      const next = shiftedPayPeriod(month === 12 ? 1 : month + 1, month === 12 ? 2028 : 2027, 11);
      const dayAfter = new Date(current.end.getFullYear(), current.end.getMonth(), current.end.getDate() + 1);
      expect(isoDate(next.start)).toBe(isoDate(dayAfter));
    }
  });
});

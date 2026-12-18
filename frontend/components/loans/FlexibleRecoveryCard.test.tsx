// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import type { CycleFlexibleRecoveries } from "@/types/loans";

vi.mock("@/hooks/useI18n", () => ({
  useT: () => (text: string, vars?: Record<string, string | number>) =>
    Object.entries(vars ?? {}).reduce((result, [key, value]) => result.replaceAll(`{${key}}`, String(value)), text),
}));
vi.mock("@/hooks/usePermission", () => ({ usePermission: () => true }));
vi.mock("next/link", () => ({ default: ({ children }: { children: ReactNode }) => <span>{children}</span> }));

const DATA: CycleFlexibleRecoveries = {
  lock_reason: "", pay_month: "Dec 2026",
  rows: [{
    loan: "loan-1", employee: "emp-1", employee_name: "Test Person", employee_code: "E0001", loan_type_name: "Salary advance",
    principal_amount: "50000.00", outstanding_balance: "50000.00", recoverable: "50000.00", amount: "0.00", net_pay: "21583.00",
  }],
};
const saveCycleRecovery = vi.fn<(cycleId: string, loanId: string, amount: string) => Promise<CycleFlexibleRecoveries>>(async () => DATA);
vi.mock("@/hooks/useLoans", () => ({
  useCycleFlexibleRecoveries: () => ({ data: DATA, loading: false, error: null, refetch: vi.fn() }),
  saveCycleRecovery: (cycleId: string, loanId: string, amount: string) => saveCycleRecovery(cycleId, loanId, amount),
  loanErrorMessage: (_err: unknown, fallback: string) => fallback,
}));

import FlexibleRecoveryCard from "./FlexibleRecoveryCard";

afterEach(() => { cleanup(); saveCycleRecovery.mockClear(); });

describe("FlexibleRecoveryCard", () => {
  it("shows the outstanding balance and saves this month's recovery", async () => {
    const onChanged = vi.fn();
    render(<FlexibleRecoveryCard cycleId="cycle-1" onChanged={onChanged} />);
    expect(screen.getByText("₹50,000.00")).toBeTruthy();
    const save = screen.getByRole("button", { name: "Save" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);   // nothing entered yet
    fireEvent.change(screen.getByLabelText("Loan recovery this month for Test Person"), { target: { value: "10000" } });
    fireEvent.click(save);
    await waitFor(() => expect(saveCycleRecovery).toHaveBeenCalledWith("cycle-1", "loan-1", "10000"));
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
  });
});

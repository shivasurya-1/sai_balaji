// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { LoanEmi } from "@/types/loans";

vi.mock("@/hooks/useI18n", () => ({
  useT: () => (text: string, vars?: Record<string, string | number>) =>
    Object.entries(vars ?? {}).reduce((result, [key, value]) => result.replaceAll(`{${key}}`, String(value)), text),
}));
vi.mock("@/hooks/useDebouncedValue", () => ({ useDebouncedValue: <T,>(value: T) => value }));
const changeInstalment = vi.fn<(id: string, change: object) => Promise<void>>(async () => undefined);
vi.mock("@/hooks/useLoans", () => ({
  changeInstalment: (id: string, change: object) => changeInstalment(id, change),
  loanErrorMessage: (_err: unknown, fallback: string) => fallback,
  useInstalmentPreview: (id: string | null, amount: string) => {
    const position = { last_due_date: "2027-04-15", last_amount: "4666.25", left: "14666.25", principal_left: "14240.00", interest_left: "426.25", net_pay: null };
    if (!id) return { data: null, loading: false, error: null };
    if (Number(amount) > 14000) return { data: null, loading: false, error: "More than the balance." };
    return { loading: false, error: null, data: {
      before: { ...position, months_left: 10 }, after: { ...position, months_left: 9 },
      plan: [{ due_date: "2027-02-15", amount, principal: "1", interest: "0", left_after: "0.00" }] } };
  },
}));

import ChangeAmountModal from "./ChangeAmountModal";

const EMI: LoanEmi = {
  id: "emi-1", installment_number: 2, due_date: "2027-02-15", principal_component: "4715.20", interest_component: "284.80", emi_amount: "5000.00",
  status: "pending", deducted_in_cycle: null, cycle_label: "", pay_month: "", original_amount: null, change_note: "", lock_reason: "",
};

afterEach(() => { cleanup(); changeInstalment.mockClear(); });

describe("ChangeAmountModal", () => {
  it("shows the new number of months and saves without a reason", async () => {
    const onSaved = vi.fn();
    render(<ChangeAmountModal emi={EMI} employeeName="Asha" onClose={vi.fn()} onSaved={onSaved} />);
    const save = screen.getByRole("button", { name: "Save change" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);   // nothing changed yet
    fireEvent.change(screen.getByLabelText(/Deduct/), { target: { value: "6000" } });
    expect(screen.getByText(/1 month shorter/)).toBeTruthy();
    fireEvent.click(save);
    await waitFor(() => expect(onSaved).toHaveBeenCalled());
    expect(changeInstalment).toHaveBeenCalledWith("emi-1", { amount: "6000", reason: "", from_now_on: false });
  });

  it("alerts and does not allow saving more than the balance", () => {
    render(<ChangeAmountModal emi={EMI} employeeName="Asha" onClose={vi.fn()} onSaved={vi.fn()} />);
    fireEvent.change(screen.getByLabelText(/Deduct/), { target: { value: "20000" } });
    expect(screen.getByRole("alert").textContent).toContain("More than the balance.");
    expect((screen.getByRole("button", { name: "Save change" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("offers the nearest rupee and refuses a third decimal", () => {
    render(<ChangeAmountModal emi={EMI} employeeName="Asha" onClose={vi.fn()} onSaved={vi.fn()} />);
    const input = screen.getByLabelText(/Deduct/) as HTMLInputElement;
    fireEvent.change(input, { target: { value: "4333.67" } });
    fireEvent.change(input, { target: { value: "4333.678" } });
    expect(input.value).toBe("4333.67");
    fireEvent.click(screen.getByRole("button", { name: /Round to/ }));
    expect(input.value).toBe("4334");
  });
});

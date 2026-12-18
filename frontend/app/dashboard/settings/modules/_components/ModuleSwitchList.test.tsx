// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import ModuleSwitchList from "./ModuleSwitchList";
import type { ModuleState } from "@/types/modules";

afterEach(() => cleanup());

const MODULES: ModuleState[] = [
  { code: "expenses", label: "Expense claims", enabled: false },
  { code: "referrals", label: "Referrals", enabled: true },
];

describe("ModuleSwitchList", () => {
  it("shows each module's state and switches one", () => {
    const onToggle = vi.fn();
    render(<ModuleSwitchList modules={MODULES} canEdit savingCode={null} onToggle={onToggle} />);
    const expenses = screen.getByRole("checkbox", { name: "Expense claims" }) as HTMLInputElement;
    expect(expenses.checked).toBe(false);
    expect(screen.getByText("Off")).toBeTruthy();
    fireEvent.click(expenses);
    expect(onToggle).toHaveBeenCalledWith("expenses", true);
  });

  it("is read-only without settings.edit", () => {
    render(<ModuleSwitchList modules={MODULES} canEdit={false} savingCode={null} onToggle={vi.fn()} />);
    expect((screen.getByRole("checkbox", { name: "Referrals" }) as HTMLInputElement).disabled).toBe(true);
    expect(screen.getByText("Only Admin can switch modules on or off.")).toBeTruthy();
  });
});

import type { PfMode } from "@/types/salarySetup";

/**
 * The client's salary sheets ask two Yes/No questions about PF, per employee:
 *  - "PF STATUS": does PF apply at all ("N" = exempted)?
 *  - "PF DEBIT MAXIMUM": "Y" = employee PF is 12% of the FULL earned Basic (it can go above ₹3,000);
 *    "N" = 12% of Basic up to the ₹25,000 ceiling. Employer PF stays on the capped wage either way.
 * These map onto the stored PF mode. A mode the questions cannot express (both_actual, branch) is kept as it is
 * unless the answers change it.
 */
export interface PfChoice {
  applicable: boolean;
  fullBasic: boolean;
}

export function pfChoiceFromMode(mode: PfMode): PfChoice {
  return {
    applicable: mode !== "not_applicable",
    fullBasic: mode === "employee_actual" || mode === "both_actual",
  };
}

export function pfModeFromChoice(choice: PfChoice, current: PfMode): PfMode {
  if (!choice.applicable) return "not_applicable";
  if (choice.fullBasic) return current === "both_actual" ? "both_actual" : "employee_actual";
  return current === "branch" || current === "capped" ? current : "capped";
}

/** Short label for lists. */
export function pfModeLabel(mode: PfMode): string {
  switch (mode) {
    case "not_applicable": return "No PF";
    case "employee_actual": return "PF on full Basic";
    case "both_actual": return "PF on full Basic (both)";
    default: return "PF up to ceiling";
  }
}

/** True when this month's payslip carries PF (employee or employer share): the "With PF" tab of the Calculation step. */
export function payslipHasPf(payslip: { pf_employee?: string | number | null; pf_employer?: string | number | null }): boolean {
  return Number(payslip.pf_employee ?? 0) > 0 || Number(payslip.pf_employer ?? 0) > 0;
}

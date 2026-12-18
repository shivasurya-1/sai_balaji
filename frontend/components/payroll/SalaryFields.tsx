"use client";

// The one set of salary inputs used wherever a salary is captured (Salary Setup, Employee Directory → Basic pay, Hire
// wizard): monthly CTC (annual shown read-only as monthly x 12), salary structure, PF applicable, PF on full Basic
// ("PF debit maximum"), ESI and, where asked for, performance hold. PF answers map onto pf_mode via lib/pfChoice.

import { useT } from "@/hooks/useI18n";
import { pfChoiceFromMode, pfModeFromChoice } from "@/lib/pfChoice";
import { annualFromMonthly, rupees } from "@/lib/salaryFields";
import type { SalaryFieldValues } from "@/types/salarySetup";

export interface SalaryStructureChoice { id: string; name: string; is_default?: boolean; is_active?: boolean }

interface Props {
  value: SalaryFieldValues;
  onChange: (next: SalaryFieldValues) => void;
  structures: SalaryStructureChoice[];
  isDisabled?: boolean;
  isCtcRequired?: boolean;
  /** Show the performance-hold tick box (Salary Setup and Basic pay; not at hire). */
  showPerformanceHold?: boolean;
  ctcError?: string | null;
}

const GRID = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 12 } as const;
const HINT = { fontSize: 11, color: "var(--on-variant)", marginTop: 4, display: "block" } as const;

export default function SalaryFields({ value, onChange, structures, isDisabled = false, isCtcRequired = true, showPerformanceHold = false, ctcError }: Props) {
  const t = useT();
  const set = <K extends keyof SalaryFieldValues>(key: K, next: SalaryFieldValues[K]) => onChange({ ...value, [key]: next });
  const pfChoice = pfChoiceFromMode(value.pfMode);
  const setPf = (applicable: boolean, fullBasic: boolean) => set("pfMode", pfModeFromChoice({ applicable, fullBasic }, value.pfMode));
  const annual = annualFromMonthly(value.monthlyCtc);
  const activeStructures = structures.filter(structure => structure.is_active !== false);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      <div style={GRID}>
        <div className="field-group">
          <label className="field-label" htmlFor="salary-monthly-ctc">{t("Monthly CTC (₹)")}{isCtcRequired && " *"}</label>
          <input id="salary-monthly-ctc" type="number" className="field-input" min={0} step={500} placeholder={t("e.g. 30000")}
            value={value.monthlyCtc} disabled={isDisabled} onChange={event => set("monthlyCtc", event.target.value)} />
          {ctcError
            ? <span role="alert" style={{ ...HINT, color: "var(--crit)" }}>{ctcError}</span>
            : <span style={HINT}>{annual > 0 ? t("Annual CTC {amount} (monthly × 12)", { amount: rupees(annual) }) : t("Gross is worked out from this by the salary structure.")}</span>}
        </div>
        <div className="field-group">
          <label className="field-label" htmlFor="salary-structure">{t("Salary structure")}</label>
          <select id="salary-structure" className="field-input field-select" value={value.salaryStructure} disabled={isDisabled}
            onChange={event => set("salaryStructure", event.target.value)}>
            <option value="">{t("— Designation / branch / company default —")}</option>
            {activeStructures.map(structure => (
              <option key={structure.id} value={structure.id}>{structure.name}{structure.is_default ? ` ${t("(Default)")}` : ""}</option>
            ))}
          </select>
        </div>
      </div>
      <div style={GRID}>
        <div className="field-group">
          <label className="field-label" htmlFor="salary-pf">{t("PF applicable")}</label>
          <select id="salary-pf" className="field-input field-select" value={pfChoice.applicable ? "yes" : "no"} disabled={isDisabled}
            onChange={event => setPf(event.target.value === "yes", pfChoice.fullBasic)}>
            <option value="yes">{t("Yes")}</option>
            <option value="no">{t("No (exempted)")}</option>
          </select>
        </div>
        <div className="field-group">
          <label className="field-label" htmlFor="salary-esi">{t("ESI")}</label>
          <select id="salary-esi" className="field-input field-select" value={value.esiMode} disabled={isDisabled}
            onChange={event => set("esiMode", event.target.value === "not_applicable" ? "not_applicable" : "state")}>
            <option value="state">{t("Follow the state ESI rules")}</option>
            <option value="not_applicable">{t("No ESI")}</option>
          </select>
        </div>
      </div>
      {pfChoice.applicable && (
        <div className="field-group">
          <label className="field-label" htmlFor="salary-pf-full">{t("PF on full Basic (PF debit maximum)")}</label>
          <select id="salary-pf-full" className="field-input field-select" value={pfChoice.fullBasic ? "yes" : "no"} disabled={isDisabled}
            onChange={event => setPf(true, event.target.value === "yes")}>
            <option value="no">{t("No: 12% of Basic up to the ₹25,000 ceiling (max ₹3,000)")}</option>
            <option value="yes">{t("Yes: 12% of the full Basic, no ceiling")}</option>
          </select>
          <span style={HINT}>{t("Only the employee's PF changes. Employer PF stays on Basic up to the ceiling, so CTC and Gross do not change.")}</span>
        </div>
      )}
      {showPerformanceHold && (
        <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 13 }}>
          <input type="checkbox" checked={value.performanceHold} disabled={isDisabled} onChange={event => set("performanceHold", event.target.checked)} />
          {t("Hold part of the pay for performance (the share is set in Payroll Config)")}
        </label>
      )}
    </div>
  );
}

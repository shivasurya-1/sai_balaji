"use client";

// Assign / update one employee's annual CTC. Empty or non-positive input is refused with a message (never silently),
// and the server says "no change" when the salary is already what is being saved.

import { useState } from "react";
import Modal from "@/components/Modal";
import DateInput from "@/components/shared/DateInput";
import type { SalaryStructureListItem } from "@/types/payroll";
import type { EsiMode, PfMode, SalarySetupRow } from "@/types/salarySetup";
import { formatDate } from "@/lib/formatDate";
import { useT } from "@/hooks/useI18n";

interface Props {
  employee: SalarySetupRow;
  structures: SalaryStructureListItem[];
  onClose: () => void;
  /** Throws a readable error to show in the dialog; resolves when the salary is saved. */
  onSave: (values: SalaryValues) => Promise<void>;
}

export interface SalaryValues {
  annual_ctc: string;
  effective_from: string;
  salary_structure: string | null;
  pf_mode: PfMode;
  esi_mode: EsiMode;
  performance_hold: boolean;
}

const PF_MODES: { value: PfMode; label: string }[] = [
  { value: "branch", label: "Follow the branch PF settings" },
  { value: "capped", label: "PF on wage up to the ceiling" },
  { value: "employee_actual", label: "Employee PF on full wage, employer capped" },
  { value: "both_actual", label: "Employee & employer PF on full wage" },
  { value: "not_applicable", label: "No PF" },
];

const formatRupees = (amount: number | string) => `₹${Number(amount).toLocaleString("en-IN", { minimumFractionDigits: 0 })}`;

export default function SalaryAssignModal({ employee, structures, onClose, onSave }: Props) {
  const t = useT();
  const current = employee.salary;
  const [annualCtc, setAnnualCtc] = useState(current ? String(Math.round(Number(current.annual_ctc))) : "");
  const [effectiveFrom, setEffectiveFrom] = useState(current?.effective_from ?? new Date().toISOString().split("T")[0]);
  const [structure, setStructure] = useState(current?.salary_structure ?? "");
  const [pfMode, setPfMode] = useState<PfMode>(current?.pf_mode ?? "branch");
  const [esiMode, setEsiMode] = useState<EsiMode>(current?.esi_mode ?? "state");
  const [performanceHold, setPerformanceHold] = useState(current?.performance_hold ?? false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    const amount = Number(annualCtc);
    if (annualCtc.trim() === "") { setError(t("Enter the annual CTC.")); return; }
    if (!Number.isFinite(amount) || amount <= 0) { setError(t("Annual CTC must be a number greater than 0.")); return; }
    if (!effectiveFrom) { setError(t("Choose the date this takes effect.")); return; }
    setError(null);
    setIsSaving(true);
    try {
      await onSave({
        annual_ctc: annualCtc, effective_from: effectiveFrom, salary_structure: structure || null,
        pf_mode: pfMode, esi_mode: esiMode, performance_hold: performanceHold,
      });
    } catch (err: unknown) {
      setError((err as { message?: string })?.message || t("Failed to save the salary."));
      setIsSaving(false);
    }
  }

  return (
    <Modal
      title={<><i className="ti ti-currency-rupee" style={{ marginRight: 8 }} />{current ? t("Update CTC") : t("Assign CTC")} — {employee.full_name}</>}
      onClose={onClose}
      maxWidth={480}
      footer={
        <>
          <button className="btn btn-ghost" type="button" onClick={onClose}>{t("Cancel")}</button>
          <button className="btn btn-filled" type="button" onClick={submit} disabled={isSaving}>
            {isSaving ? <><i className="ti ti-loader-2 animate-spin" /> {t("Saving…")}</> : <><i className="ti ti-check" /> {t("Save CTC")}</>}
          </button>
        </>
      }
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
        {error && <div className="alert alert-error" role="alert" style={{ marginBottom: 0 }}><i className="ti ti-alert-circle" /><span>{error}</span></div>}
        <div style={{ padding: "10px 14px", background: "var(--bg-low)", borderRadius: "var(--radius)", fontSize: 12, color: "var(--on-variant)" }}>
          <strong>{employee.employee_id}</strong> · {employee.department || "—"} · {employee.branch || "—"}
        </div>
        {current && (
          <div className="alert alert-info" style={{ marginBottom: 0 }}>
            <i className="ti ti-info-circle" />
            <span>{t("Current CTC:")} <strong>{formatRupees(current.annual_ctc)}{t("/year")}</strong> {t("(effective {date}). Saving a different amount adds a new record; saving the same amount changes nothing.", { date: formatDate(current.effective_from) })}</span>
          </div>
        )}
        <div className="form-row cols-2">
          <div className="field-group">
            <label className="field-label">{t("Annual CTC (₹) *")}</label>
            <input type="number" className="field-input" min={0} step={1000} placeholder={t("e.g. 600000")} value={annualCtc} onChange={event => setAnnualCtc(event.target.value)} />
            {annualCtc && Number(annualCtc) > 0 && <span style={{ fontSize: 11, color: "var(--on-variant)", marginTop: 4, display: "block" }}>{t("Monthly: {amount}", { amount: formatRupees(Number(annualCtc) / 12) })}</span>}
          </div>
          <div className="field-group">
            <label className="field-label">{t("Effective From *")}</label>
            <DateInput className="field-input" value={effectiveFrom} onChange={setEffectiveFrom} />
          </div>
        </div>
        <div className="field-group">
          <label className="field-label">{t("Salary Structure Override")}</label>
          <select className="field-input field-select" value={structure} onChange={event => setStructure(event.target.value)}>
            <option value="">{t("— Use Company Code / company default —")}</option>
            {structures.filter(item => item.is_active).map(item => <option key={item.id} value={item.id}>{item.name}{item.is_default ? ` ${t("(Default)")}` : ""}</option>)}
          </select>
        </div>
        <div className="form-row cols-2">
          <div className="field-group">
            <label className="field-label">{t("PF")}</label>
            <select className="field-input field-select" value={pfMode} onChange={event => setPfMode(PF_MODES.find(mode => mode.value === event.target.value)?.value ?? "branch")}>
              {PF_MODES.map(mode => <option key={mode.value} value={mode.value}>{t(mode.label)}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">{t("ESI")}</label>
            <select className="field-input field-select" value={esiMode} onChange={event => setEsiMode(event.target.value === "not_applicable" ? "not_applicable" : "state")}>
              <option value="state">{t("Follow the state ESI rules")}</option>
              <option value="not_applicable">{t("No ESI")}</option>
            </select>
          </div>
        </div>
        <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 13 }}>
          <input type="checkbox" checked={performanceHold} onChange={event => setPerformanceHold(event.target.checked)} />
          {t("Hold part of the pay for performance (the share is set in Payroll Config)")}
        </label>
      </div>
    </Modal>
  );
}

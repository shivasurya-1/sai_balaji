"use client";

// Assign / update one employee's monthly CTC (the client works in monthly CTC only; it is stored as 12 x monthly). Empty or non-positive input is refused with a message (never silently),
// and the server says "no change" when the salary is already what is being saved. The inputs are the shared SalaryFields and the
// box below them is the real payroll engine's full-month figure for those inputs.

import { useState } from "react";
import Modal from "@/components/Modal";
import DateInput from "@/components/shared/DateInput";
import SalaryFields from "@/components/payroll/SalaryFields";
import SalaryPreviewBox from "@/components/payroll/SalaryPreviewBox";
import type { SalaryStructureListItem } from "@/types/payroll";
import type { EsiMode, PfMode, SalaryFieldValues, SalarySetupRow } from "@/types/salarySetup";
import { formatDate } from "@/lib/formatDate";
import { parseApiError } from "@/lib/apiError";
import { monthlyCtcError, rupees, salaryFieldsFromRecord } from "@/lib/salaryFields";
import { useT } from "@/hooks/useI18n";
import { useSalaryPreview } from "@/hooks/useSalaryPreview";

interface Props {
  employee: SalarySetupRow;
  structures: SalaryStructureListItem[];
  onClose: () => void;
  /** Throws a readable error to show in the dialog; resolves when the salary is saved. */
  onSave: (values: SalaryValues) => Promise<void>;
}

export interface SalaryValues {
  monthly_ctc: string;
  effective_from: string;
  salary_structure: string | null;
  pf_mode: PfMode;
  esi_mode: EsiMode;
  performance_hold: boolean;
}

export default function SalaryAssignModal({ employee, structures, onClose, onSave }: Props) {
  const t = useT();
  const current = employee.salary;
  const [fields, setFields] = useState<SalaryFieldValues>(() => salaryFieldsFromRecord(current));
  const [effectiveFrom, setEffectiveFrom] = useState(current?.effective_from ?? new Date().toISOString().split("T")[0]);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const preview = useSalaryPreview(fields, { employee: employee.uuid });

  async function submit() {
    const ctcProblem = monthlyCtcError(fields.monthlyCtc, true);
    if (ctcProblem) { setError(ctcProblem); return; }
    if (!effectiveFrom) { setError(t("Choose the date this takes effect.")); return; }
    setError(null);
    setIsSaving(true);
    try {
      await onSave({
        monthly_ctc: fields.monthlyCtc.trim(), effective_from: effectiveFrom, salary_structure: fields.salaryStructure || null,
        pf_mode: fields.pfMode, esi_mode: fields.esiMode, performance_hold: fields.performanceHold,
      });
    } catch (err: unknown) {
      setError(parseApiError(err, t("Failed to save the salary.")).message);
      setIsSaving(false);
    }
  }

  return (
    <Modal
      title={<><i className="ti ti-currency-rupee" style={{ marginRight: 8 }} />{current ? t("Update CTC") : t("Assign CTC")} — {employee.full_name}</>}
      onClose={onClose}
      maxWidth={560}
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
            <span>{t("Current CTC:")} <strong>{rupees(Number(current.annual_ctc) / 12)}{t("/month")}</strong> {t("(effective {date}). Saving a different amount adds a new record; saving the same amount changes nothing.", { date: formatDate(current.effective_from) })}</span>
          </div>
        )}
        <div className="field-group">
          <label className="field-label">{t("Effective From *")}</label>
          <DateInput className="field-input" value={effectiveFrom} onChange={setEffectiveFrom} />
        </div>
        <SalaryFields value={fields} onChange={setFields} structures={structures} showPerformanceHold />
        <SalaryPreviewBox state={preview} />
      </div>
    </Modal>
  );
}

"use client";

// Edit one salary component's name, value and taxability. Nothing is saved here: the change is handed back to be
// scheduled from an effective date (the next payroll cycle by default), so payslips already issued never change and the
// audit log keeps the old and new values.

import { useState } from "react";
import Modal from "@/components/Modal";
import type { SalaryComponent } from "@/types/payroll";
import { useT } from "@/hooks/useI18n";

export interface ComponentEdit {
  name: string;
  value: string;
  is_taxable: boolean;
}

interface Props {
  component: SalaryComponent;
  /** "% of Gross" or "% of CTC", as the structure works it out. */
  percentLabel: string;
  onClose: () => void;
  onSchedule: (changes: Partial<ComponentEdit>) => void;
}

const PERCENT_TYPES = ["percentage_of_ctc", "percentage_of_basic", "percentage_of_basic_plus_da"];

export default function EditComponentModal({ component, percentLabel, onClose, onSchedule }: Props) {
  const t = useT();
  const [name, setName] = useState(component.name);
  const [value, setValue] = useState(String(Number(component.value)));
  const [isTaxable, setIsTaxable] = useState(component.is_taxable);
  const [error, setError] = useState<string | null>(null);
  const isPercent = PERCENT_TYPES.includes(component.calculation_type);
  const hasValue = isPercent || component.calculation_type === "fixed";

  function next() {
    const amount = Number(value);
    if (!name.trim()) { setError(t("Enter a component name.")); return; }
    if (hasValue && (value.trim() === "" || Number.isNaN(amount) || amount < 0)) { setError(t("Enter a non-negative value.")); return; }
    if (isPercent && amount > 100) { setError(t("Percentage cannot exceed 100.")); return; }
    const changes: Partial<ComponentEdit> = {};
    if (name.trim() !== component.name) changes.name = name.trim();
    if (hasValue && amount !== Number(component.value)) changes.value = String(amount);
    if (isTaxable !== component.is_taxable) changes.is_taxable = isTaxable;
    if (Object.keys(changes).length === 0) { setError(t("Nothing has changed.")); return; }
    onSchedule(changes);
  }

  return (
    <Modal
      title={<><i className="ti ti-edit" style={{ marginRight: 8, color: "var(--primary)" }} />{t("Edit component")} — {component.name}</>}
      onClose={onClose}
      maxWidth={480}
      footer={
        <>
          <button className="btn btn-ghost" type="button" onClick={onClose}>{t("Cancel")}</button>
          <button className="btn btn-filled" type="button" onClick={next}>{t("Next: choose effective date")}</button>
        </>
      }
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        {error && <div className="alert alert-error" role="alert" style={{ marginBottom: 0 }}><i className="ti ti-alert-circle" /><span>{error}</span></div>}
        <div className="field-group">
          <label className="field-label" htmlFor="edit-component-name">{t("Component name")}</label>
          <input id="edit-component-name" className="field-input" value={name} onChange={event => setName(event.target.value)} />
        </div>
        {hasValue && (
          <div className="field-group">
            <label className="field-label" htmlFor="edit-component-value">{isPercent ? t(percentLabel) : t("Amount (₹)")}</label>
            <input id="edit-component-value" type="number" min={0} step="0.01" className="field-input" value={value} onChange={event => setValue(event.target.value)} />
            {isPercent && (
              <span style={{ fontSize: 11, color: "var(--on-variant)", marginTop: 4, display: "block" }}>
                {t("Keep the percentages of the structure adding up to 100, or Gross will not be fully split.")}
              </span>
            )}
          </div>
        )}
        <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 13 }}>
          <input type="checkbox" checked={isTaxable} onChange={event => setIsTaxable(event.target.checked)} />
          {t("Taxable")}
        </label>
      </div>
    </Modal>
  );
}

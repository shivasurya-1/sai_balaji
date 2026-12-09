"use client";

// "Add range": a new numeric ID range for one worker type. It starts issuing from its first number once the type's lower ranges are
// used up (or straight away, if they are deactivated). The server refuses a range that overlaps any other.

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import type { NewRangeInput } from "@/hooks/useEmployeeSeries";
import { MONO_FONT } from "./employeeCodeView";

interface Props {
  /** Worker types to choose from: value and label. */
  types: { value: string; label: string }[];
  onAdd: (input: NewRangeInput) => Promise<string | null>;
  onClose: () => void;
}

export default function AddRangeForm({ types, onAdd, onClose }: Props) {
  const t = useT();
  const [employmentType, setEmploymentType] = useState(types[0]?.value ?? "");
  const [name, setName] = useState("");
  const [rangeStart, setRangeStart] = useState("");
  const [rangeEnd, setRangeEnd] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function submit() {
    if (!/^\d+$/.test(rangeStart) || !/^\d+$/.test(rangeEnd)) { setProblem(t("Enter both numbers as whole numbers.")); return; }
    if (Number(rangeEnd) <= Number(rangeStart)) { setProblem(t("Range to must be greater than range from.")); return; }
    setIsSaving(true);
    setProblem(null);
    const failure = await onAdd({ employment_type: employmentType, name: name.trim(), range_start: Number(rangeStart), range_end: Number(rangeEnd) });
    setIsSaving(false);
    if (failure) setProblem(failure);
    else onClose();
  }

  return (
    <section aria-label={t("Add range")} className="card" style={{ padding: "16px 20px", marginBottom: 18 }}>
      <div style={{ fontSize: 14, fontWeight: 800, marginBottom: 4 }}>{t("Add range")}</div>
      <p style={{ margin: "0 0 12px", fontSize: 12.5, color: "var(--on-variant)" }}>
        {t("The first ID issued is the number after 'Range from'. A worker type uses its lowest active range first and moves to the next when it is full.")}
      </p>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "flex-end" }}>
        <label style={{ fontSize: 12.5, fontWeight: 600 }}>{t("Worker type")}
          <select className="field-input field-select" value={employmentType} onChange={event => setEmploymentType(event.target.value)} style={{ display: "block", minWidth: 150 }}>
            {types.map(type => <option key={type.value} value={type.value}>{t(type.label)}</option>)}
          </select>
        </label>
        <label style={{ fontSize: 12.5, fontWeight: 600 }}>{t("Name (optional)")}
          <input className="field-input" value={name} maxLength={100} onChange={event => setName(event.target.value)} placeholder={t("e.g. Interns 2027")} style={{ display: "block", width: 180 }} />
        </label>
        <label style={{ fontSize: 12.5, fontWeight: 600 }}>{t("Range from")}
          <input className="field-input" type="number" value={rangeStart} onChange={event => setRangeStart(event.target.value)} style={{ display: "block", width: 130, fontFamily: MONO_FONT }} />
        </label>
        <label style={{ fontSize: 12.5, fontWeight: 600 }}>{t("Range to")}
          <input className="field-input" type="number" value={rangeEnd} onChange={event => setRangeEnd(event.target.value)} style={{ display: "block", width: 130, fontFamily: MONO_FONT }} />
        </label>
        <div style={{ display: "flex", gap: 8 }}>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose} disabled={isSaving}>{t("Cancel")}</button>
          <button type="button" className="btn btn-filled btn-sm" onClick={submit} disabled={isSaving}>{isSaving ? t("Saving…") : t("Add range")}</button>
        </div>
      </div>
      {problem && <div role="alert" className="field-error-msg" style={{ marginTop: 8 }}>{problem}</div>}
    </section>
  );
}

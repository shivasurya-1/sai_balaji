"use client";

// A short scrolling list of checkboxes for picking several values (branches, roles, units, sites). Nothing picked = "any".

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import type { PickOption } from "@/types/approvalGroups";

interface Props {
  label: string;
  options: PickOption[];
  values: string[];
  onChange: (values: string[]) => void;
  emptyHint?: string;
}

export default function PickList({ label, options, values, onChange, emptyHint }: Props) {
  const t = useT();
  const [query, setQuery] = useState("");
  const shown = options.filter(option => option.label.toLowerCase().includes(query.trim().toLowerCase()));
  const toggle = (value: string) => onChange(values.includes(value) ? values.filter(item => item !== value) : [...values, value]);

  return (
    <fieldset className="field-group" style={{ margin: 0, border: 0, padding: 0 }}>
      <legend className="field-label">{label} {values.length > 0 && <span style={{ color: "var(--on-variant)", fontWeight: 400 }}>({values.length})</span>}</legend>
      {options.length > 8 && (
        <input className="field-input" aria-label={t("Search {label}", { label })} placeholder={t("Search…")} value={query}
          onChange={event => setQuery(event.target.value)} style={{ marginBottom: 6 }} />
      )}
      <div style={{ maxHeight: 140, overflowY: "auto", border: "1px solid var(--outline-v)", borderRadius: 10, padding: "6px 10px" }}>
        {shown.length === 0 && <div style={{ fontSize: 12, color: "var(--on-variant)" }}>{t("Nothing to pick.")}</div>}
        {shown.map(option => (
          <label key={option.value} className="module-check" style={{ display: "flex", gap: 6, fontSize: 13, padding: "2px 0" }}>
            <input type="checkbox" checked={values.includes(option.value)} onChange={() => toggle(option.value)} />
            <span>{option.label}</span>
          </label>
        ))}
      </div>
      {values.length === 0 && emptyHint && <p className="hint" style={{ fontSize: 11.5, margin: "4px 0 0", color: "var(--on-variant)" }}>{emptyHint}</p>}
    </fieldset>
  );
}

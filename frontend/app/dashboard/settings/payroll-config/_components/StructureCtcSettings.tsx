"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import { designationNameOptions, useDesignations } from "@/hooks/useDesignations";
import type { SalaryStructure } from "@/types/payroll";

interface StructureCtcSettingsProps {
  structure: SalaryStructure;
  onSaved: () => void;
}

/** How this structure turns the CTC into pay, and which designations use it by default. */
export default function StructureCtcSettings({ structure, onSaved }: StructureCtcSettingsProps) {
  const t = useT();
  const [includesPf, setIncludesPf] = useState(structure.ctc_includes_employer_pf);
  const [esiInCtc, setEsiInCtc] = useState(structure.employer_esi_in_ctc);
  const [designations, setDesignations] = useState<string[]>(structure.designations);
  const { designations: designationList, loading: designationsLoading } = useDesignations();
  const designationOptions = designationNameOptions(designationList, structure.designations);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);

  async function save() {
    setSaving(true);
    setMessage(null);
    try {
      await clientApi.put(API.payroll.structure(structure.id), {
        ctc_includes_employer_pf: includesPf,
        employer_esi_in_ctc: includesPf && esiInCtc,
        designations,
      });
      setMessage({ text: t("Saved. It applies from the next payroll run."), isError: false });
      onSaved();
    } catch (err: unknown) {
      setMessage({ text: (err as { response?: { data?: { message?: string } } })?.response?.data?.message || t("Could not save."), isError: true });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="px-5 py-4 border-b border-[var(--outline-v)] flex flex-col gap-3" style={{ background: "var(--bg-low)" }}>
      <label className="flex items-start gap-2 text-[13px]" style={{ color: "var(--on-bg)" }}>
        <input type="checkbox" className="mt-1" checked={includesPf} onChange={e => setIncludesPf(e.target.checked)} />
        <span>
          <b>{t("CTC includes employer PF")}</b>
          <span className="block text-[11px]" style={{ color: "var(--outline)" }}>
            {t("Gross = CTC less employer PF (12% of Basic, up to the PF wage ceiling) and, when the next setting is on and Gross is within the ESI limit, employer ESI. The components below split Gross, rounded to the rupee; loss of pay is worked out on Gross.")}
          </span>
        </span>
      </label>
      <label className="flex items-start gap-2 text-[13px]" style={{ color: includesPf ? "var(--on-bg)" : "var(--outline)" }}>
        <input type="checkbox" className="mt-1" disabled={!includesPf} checked={includesPf && esiInCtc} onChange={e => setEsiInCtc(e.target.checked)} />
        <span>
          <b>{t("Employer ESI also comes out of the CTC")}</b>
          <span className="block text-[11px]" style={{ color: "var(--outline)" }}>
            {t("For employees covered by ESI. When off, the company pays employer ESI on top of the CTC.")}
          </span>
        </span>
      </label>
      <div className="flex flex-col gap-1">
        <label className="text-[12px] font-semibold" style={{ color: "var(--on-bg)" }}>{t("Used by default for these designations")}</label>
        <div className="flex flex-wrap gap-x-4 gap-y-2 rounded-lg border border-[var(--outline-v)] px-3 py-2" style={{ maxHeight: 140, overflowY: "auto", background: "var(--surface)" }}>
          {designationOptions.length === 0 ? (
            <span className="text-[12px]" style={{ color: "var(--on-variant)" }}>
              {designationsLoading ? t("Loading…") : t("No designations yet. Add them in Org chart → Designations.")}
            </span>
          ) : designationOptions.map(name => (
            <label key={name} className="module-check text-[13px]">
              <input
                type="checkbox" checked={designations.includes(name)}
                onChange={() => setDesignations(current => current.includes(name) ? current.filter(n => n !== name) : [...current, name])}
              />
              <span>{name}</span>
            </label>
          ))}
        </div>
        <span className="text-[11px]" style={{ color: "var(--outline)" }}>{t("When HR sets up a salary, this structure is picked for employees with these designations.")}</span>
      </div>
      <div className="flex items-center gap-3">
        <button className="btn btn-filled btn-sm" onClick={save} disabled={saving}>{saving ? t("Saving…") : t("Save")}</button>
        {message && <span className="text-[12px]" style={{ color: message.isError ? "var(--error)" : "var(--success)" }}>{message.text}</span>}
      </div>
    </div>
  );
}

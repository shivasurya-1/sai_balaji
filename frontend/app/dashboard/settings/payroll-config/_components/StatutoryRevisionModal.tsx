"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import DateInput from "@/components/shared/DateInput";
import { useT } from "@/hooks/useI18n";

interface Props {
  stateName: string;
  saving: boolean;
  onClose: () => void;
  onConfirm: (meta: { effective_from: string; source_citation: string; change_note: string }) => void;
}

export default function StatutoryRevisionModal({ stateName, saving, onClose, onConfirm }: Props) {
  const t = useT();
  const [effectiveFrom, setEffectiveFrom] = useState(new Date().toISOString().split("T")[0]);
  const [sourceCitation, setSourceCitation] = useState("");
  const [changeNote, setChangeNote] = useState("");

  function submit() {
    if (!effectiveFrom) return;
    onConfirm({
      effective_from: effectiveFrom,
      source_citation: sourceCitation.trim(),
      change_note: changeNote.trim(),
    });
  }

  return (
    <Modal
      title={t("Save Statutory Update — {state}", { state: stateName })}
      onClose={onClose}
      maxWidth={460}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>{t("Cancel")}</button>
          <button type="button" className="btn btn-filled" onClick={submit} disabled={saving || !effectiveFrom}>
            {saving ? <><i className="ti ti-loader-2 animate-spin" /> {t("Saving…")}</> : <><i className="ti ti-check" /> {t("Save Revision")}</>}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="alert alert-info" style={{ marginBottom: 0 }}>
          <i className="ti ti-info-circle" />
          <span>
            {t("Past payroll cycles and saved payslips are never changed. Payroll cycles ending on or after the effective date will use these rates.")}
          </span>
        </div>

        <div className="field-group">
          <label className="field-label">{t("Effective From *")}</label>
          <DateInput className="field-input" value={effectiveFrom} onChange={setEffectiveFrom} />
          <div className="text-[11px] text-[var(--outline)] mt-1">
            {t("Pick a future date to schedule an upcoming government notification ahead of time.")}
          </div>
        </div>

        <div className="field-group">
          <label className="field-label">{t("Government Notification / Source (optional)")}</label>
          <input
            type="text"
            className="field-input"
            placeholder={t("e.g. Karnataka PT Amendment Act 33 of 2025")}
            value={sourceCitation}
            onChange={e => setSourceCitation(e.target.value)}
          />
        </div>

        <div className="field-group">
          <label className="field-label">{t("Change Note (optional)")}</label>
          <input
            type="text"
            className="field-input"
            placeholder={t("e.g. Updated PT threshold and Feb ₹300 slab")}
            value={changeNote}
            onChange={e => setChangeNote(e.target.value)}
          />
        </div>
      </div>
    </Modal>
  );
}

"use client";

// Admin's "New review cycle": a name, the period it covers, an optional decide-by date and who is left out by default.
// Who is in it is chosen next, on the cycle page, before anything is launched.

import { useState } from "react";
import { useRouter } from "next/navigation";
import Modal from "@/components/Modal";
import { useT } from "@/hooks/useI18n";
import { createCycle } from "@/hooks/useReviewCycles";
import { parseApiError } from "@/lib/apiError";

export default function NewCycleModal({ onClose }: { onClose: () => void }) {
  const t = useT();
  const router = useRouter();
  const year = new Date().getFullYear();
  const [form, setForm] = useState({
    name: t("Annual review {year}", { year }), period_start: `${year}-01-01`, period_end: `${year}-12-31`, due_date: "",
    joined_before: "", exclude_probation: true, exclude_on_notice: true,
  });
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");

  function set<K extends keyof typeof form>(key: K, value: (typeof form)[K]) {
    setForm(current => ({ ...current, [key]: value }));
  }

  async function save() {
    setIsSaving(true); setProblem("");
    try {
      const cycle = await createCycle({ ...form, name: form.name.trim(), due_date: form.due_date || undefined, joined_before: form.joined_before || undefined });
      router.push(`/dashboard/reviews/cycles/${cycle.id}`);
    } catch (err) {
      setProblem(parseApiError(err, t("The cycle could not be created. Please try again.")).message);
      setIsSaving(false);
    }
  }

  return (
    <Modal title={t("New review cycle")} onClose={onClose} closeDisabled={isSaving}
      footer={<>
        <button type="button" className="btn btn-ghost" onClick={onClose} disabled={isSaving}>{t("Cancel")}</button>
        <button type="button" className="btn btn-filled" onClick={save} disabled={isSaving || !form.name.trim()}>
          <i className="ti ti-arrow-right" aria-hidden="true" /> {isSaving ? t("Saving…") : t("Create and choose who is in it")}
        </button>
      </>}>
      <div style={{ display: "grid", gap: 14 }}>
        <div>
          <label className="field-label" htmlFor="cy-name">{t("Name")}</label>
          <input id="cy-name" className="field-input" value={form.name} maxLength={150} onChange={event => set("name", event.target.value)} />
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
          <div>
            <label className="field-label" htmlFor="cy-start">{t("Period from")}</label>
            <input id="cy-start" type="date" className="field-input" value={form.period_start} onChange={event => set("period_start", event.target.value)} />
          </div>
          <div>
            <label className="field-label" htmlFor="cy-end">{t("Period to")}</label>
            <input id="cy-end" type="date" className="field-input" value={form.period_end} onChange={event => set("period_end", event.target.value)} />
          </div>
          <div>
            <label className="field-label" htmlFor="cy-due">{t("Decide by (optional)")}</label>
            <input id="cy-due" type="date" className="field-input" value={form.due_date} onChange={event => set("due_date", event.target.value)} />
          </div>
          <div>
            <label className="field-label" htmlFor="cy-joined">{t("Only people who joined before (optional)")}</label>
            <input id="cy-joined" type="date" className="field-input" value={form.joined_before} onChange={event => set("joined_before", event.target.value)} />
          </div>
        </div>
        <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <input type="checkbox" checked={form.exclude_probation} onChange={event => set("exclude_probation", event.target.checked)} />
          {t("Leave out people still on probation")}
        </label>
        <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <input type="checkbox" checked={form.exclude_on_notice} onChange={event => set("exclude_on_notice", event.target.checked)} />
          {t("Leave out people serving notice")}
        </label>
        {problem && <div className="alert alert-error">{problem}</div>}
      </div>
    </Modal>
  );
}

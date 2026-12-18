"use client";

// Review automation timings (Admin): how many days before probation ends the review opens, and reminders for late input.

import { useState } from "react";
import DateInput from "@/components/shared/DateInput";
import { useT } from "@/hooks/useI18n";
import { saveReviewSettings, useReviewSettings } from "@/hooks/useReviewCycles";
import { parseApiError } from "@/lib/apiError";
import type { ReviewSettingsData } from "@/types/reviewCycle";

function TimingsForm({ initial }: { initial: ReviewSettingsData }) {
  const t = useT();
  const [form, setForm] = useState(initial);
  const [isSaving, setIsSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [problem, setProblem] = useState("");

  async function save() {
    setIsSaving(true); setProblem(""); setMessage("");
    try {
      setForm(await saveReviewSettings(form));
      setMessage(t("Saved."));
    } catch (err) {
      setProblem(parseApiError(err, t("The settings could not be saved.")).message);
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div style={{ display: "grid", gap: 12, maxWidth: 520 }}>
      <label className="field-label" htmlFor="rs-from">{t("Review probation only for people who joined on or after")}</label>
      <DateInput id="rs-from" className="field-input" style={{ maxWidth: 180 }} value={form.probation_reviews_from}
        onChange={isoDate => setForm({ ...form, probation_reviews_from: isoDate })} />
      <label className="field-label" htmlFor="rs-alert">{t("Open the probation review this many days before probation ends (1–60)")}</label>
      <input id="rs-alert" type="number" min={1} max={60} className="field-input" style={{ maxWidth: 120 }} value={form.probation_alert_days}
        onChange={event => setForm({ ...form, probation_alert_days: Number(event.target.value) })} />
      <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
        <input type="checkbox" checked={form.reminders_enabled} onChange={event => setForm({ ...form, reminders_enabled: event.target.checked })} />
        {t("Remind people whose input is due or late")}
      </label>
      <label className="field-label" htmlFor="rs-every">{t("Remind again every this many days while it is late (1–30)")}</label>
      <input id="rs-every" type="number" min={1} max={30} className="field-input" style={{ maxWidth: 120 }} value={form.reminder_every_days}
        disabled={!form.reminders_enabled} onChange={event => setForm({ ...form, reminder_every_days: Number(event.target.value) })} />
      <div><button type="button" className="btn btn-filled btn-sm" disabled={isSaving} onClick={save}>{isSaving ? t("Saving…") : t("Save")}</button></div>
      {message && <div className="alert alert-success">{message}</div>}
      {problem && <div className="alert alert-error">{problem}</div>}
    </div>
  );
}

export default function ReviewTimingsCard() {
  const t = useT();
  const { data, loading, error } = useReviewSettings();
  return (
    <section className="rv-card" aria-labelledby="rs-t-title">
      <h2 className="rv-card-title" id="rs-t-title"><i className="ti ti-clock-cog" aria-hidden="true" /> {t("Timings")}</h2>
      <p className="rv-card-sub">{t("Used by the daily review run.")}</p>
      {loading && !data && <p className="rv-muted">{t("Loading…")}</p>}
      {error && !data && <div className="alert alert-error">{t("The settings could not be loaded.")}</div>}
      {data && <TimingsForm initial={data} />}
    </section>
  );
}

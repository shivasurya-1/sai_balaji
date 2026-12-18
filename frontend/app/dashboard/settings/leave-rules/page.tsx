"use client";

import { useEffect, useState } from "react";
import { useT } from "@/hooks/useI18n";
import { saveLeaveRules, useLeaveRules } from "@/hooks/useLeaveRules";
import type { ExtraClSlab, LeaveRules } from "@/types/leaveRules";
import AutomaticRulesCard from "./_components/AutomaticRulesCard";
import ExtraClSlabsEditor from "./_components/ExtraClSlabsEditor";

type Draft = Omit<LeaveRules, "updated_at" | "can_edit">;

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function NumberField({ label, hint, value, min, max, disabled, onChange }: {
  label: string; hint: string; value: number; min: number; max: number; disabled: boolean; onChange: (value: number) => void;
}) {
  return (
    <div className="field-group">
      <label className="field-label">{label}</label>
      <input className="field-input" type="number" min={min} max={max} value={value} disabled={disabled} onChange={e => onChange(Number(e.target.value))} />
      <span style={{ fontSize: 11, color: "var(--on-variant)" }}>{hint}</span>
    </div>
  );
}

/** Company leave and attendance rules Head Office HR maintains (requirements section 4: configurable, not hard-coded). */
export default function LeaveRulesPage() {
  const t = useT();
  const { data, loading, refetch } = useLeaveRules();
  const [draft, setDraft] = useState<Draft | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);

  useEffect(() => {
    if (data) {
      setDraft({
        probation_days: data.probation_days, emergency_leave_max_per_month: data.emergency_leave_max_per_month,
        extra_cl_enabled: data.extra_cl_enabled, extra_cl_base_days: data.extra_cl_base_days, extra_cl_slabs: data.extra_cl_slabs,
        leave_year_start_month: data.leave_year_start_month, sunday_full_day_enabled: data.sunday_full_day_enabled,
        sunday_full_day_start: data.sunday_full_day_start, sunday_full_day_end: data.sunday_full_day_end,
        biometric_retention_days: data.biometric_retention_days,
        auto_confirm_after_probation: data.auto_confirm_after_probation, worker_leave_unpaid: data.worker_leave_unpaid,
      });
    }
  }, [data]);

  if (loading || !draft || !data) return <div className="empty-state"><div className="empty-state-desc">{t("Loading…")}</div></div>;
  const readOnly = !data.can_edit;
  const update = <K extends keyof Draft>(key: K, value: Draft[K]) => setDraft(previous => (previous ? { ...previous, [key]: value } : previous));

  async function save() {
    if (!draft) return;
    setSaving(true);
    setMessage(null);
    try {
      await saveLeaveRules(draft);
      setMessage({ text: t("Leave rules saved."), isError: false });
      refetch();
    } catch (err: unknown) {
      setMessage({ text: err instanceof Error ? err.message : t("Could not save the leave rules."), isError: true });
    } finally {
      setSaving(false);
    }
  }

  return (
    // Same header as the other settings pages: title and description on the left, Back on the right, one row.
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <div className="page-title">{t("Leave rules")}</div>
          <div className="page-sub">{t("Company rules for probation, emergency leave, extra casual leave, the leave year, Sunday working and biometric data.")}</div>
        </div>
      </div>
      {message && <div className={`alert ${message.isError ? "alert-error" : "alert-success"}`}>{message.text}</div>}
      <div className="card" style={{ padding: 20, display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))" }}>
        <NumberField label={t("Probation (days)")} hint={t("No paid leave until this many days after joining; absence is loss of pay.")}
          value={draft.probation_days} min={0} max={730} disabled={readOnly} onChange={value => update("probation_days", value)} />
        <NumberField label={t("Emergency leaves per month")} hint={t("Taken from casual leave. 0 turns emergency leave off.")}
          value={draft.emergency_leave_max_per_month} min={0} max={31} disabled={readOnly} onChange={value => update("emergency_leave_max_per_month", value)} />
        <div className="field-group">
          <label className="field-label">{t("Leave year starts in")}</label>
          <select className="field-input field-select" value={draft.leave_year_start_month} disabled={readOnly}
            onChange={e => update("leave_year_start_month", Number(e.target.value))}>
            {MONTHS.map((month, index) => <option key={month} value={index + 1}>{t(month)}</option>)}
          </select>
          <span style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("January for a calendar year, April for a financial year.")}</span>
        </div>
        <NumberField label={t("Keep biometric data after exit (days)")} hint={t("Then it is deleted automatically. Attendance records are kept.")}
          value={draft.biometric_retention_days} min={1} max={3650} disabled={readOnly} onChange={value => update("biometric_retention_days", value)} />
      </div>

      <div className="card" style={{ padding: 20, display: "flex", flexDirection: "column", gap: 12 }}>
        <label style={{ display: "flex", gap: 8, alignItems: "center", fontWeight: 600 }}>
          <input type="checkbox" checked={draft.sunday_full_day_enabled} disabled={readOnly} onChange={e => update("sunday_full_day_enabled", e.target.checked)} />
          {t("Sunday working counts as a full day")}
        </label>
        <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
          <span>{t("When worked from")}</span>
          <input className="field-input" type="time" style={{ width: 130 }} value={draft.sunday_full_day_start.slice(0, 5)} disabled={readOnly || !draft.sunday_full_day_enabled}
            onChange={e => update("sunday_full_day_start", e.target.value)} />
          <span>{t("to")}</span>
          <input className="field-input" type="time" style={{ width: 130 }} value={draft.sunday_full_day_end.slice(0, 5)} disabled={readOnly || !draft.sunday_full_day_enabled}
            onChange={e => update("sunday_full_day_end", e.target.value)} />
        </div>
      </div>

      <AutomaticRulesCard autoConfirm={draft.auto_confirm_after_probation} workerLeaveUnpaid={draft.worker_leave_unpaid} readOnly={readOnly}
        onAutoConfirm={value => update("auto_confirm_after_probation", value)} onWorkerLeaveUnpaid={value => update("worker_leave_unpaid", value)} />

      <ExtraClSlabsEditor enabled={draft.extra_cl_enabled} baseDays={draft.extra_cl_base_days} slabs={draft.extra_cl_slabs} readOnly={readOnly}
        onEnabled={value => update("extra_cl_enabled", value)} onBaseDays={value => update("extra_cl_base_days", value)}
        onSlabs={(slabs: ExtraClSlab[]) => update("extra_cl_slabs", slabs)} />

      {!readOnly && (
        <div>
          <button className="btn btn-filled" onClick={save} disabled={saving}>{saving ? t("Saving…") : t("Save rules")}</button>
        </div>
      )}
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import { useT } from "@/hooks/useI18n";
import { saveEmployeeIdFormat, useEmployeeIdFormat } from "@/hooks/useEmployeeIdFormat";
import type { EmployeeIdFormatSettings } from "@/types/employeeIdFormat";
import { EMPLOYEE_ID_CSS } from "./_components/employeeIdStyles";
import IdFormatCard from "./_components/IdFormatCard";
import TypeCategoryCard from "./_components/TypeCategoryCard";

/** Settings > Employee ID: how new IDs are built (E1124002, W1124001, E-001) and which employment type gets which. */
export default function EmployeeIdSettingsPage() {
  const t = useT();
  const { data, loading, error, refetch } = useEmployeeIdFormat();
  const [draft, setDraft] = useState<EmployeeIdFormatSettings | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);

  useEffect(() => {
    if (data) {
      setDraft({
        employee_letter: data.employee_letter, worker_letter: data.worker_letter, temporary_prefix: data.temporary_prefix,
        sequence_digits: data.sequence_digits, temporary_digits: data.temporary_digits, type_categories: data.type_categories,
      });
    }
  }, [data]);

  if (error && !data) return <div className="alert alert-error">{t("The employee ID settings could not be loaded.")}</div>;
  if (loading || !draft || !data) return <div className="empty-state"><div className="empty-state-desc">{t("Loading…")}</div></div>;
  const update = <K extends keyof EmployeeIdFormatSettings>(key: K, value: EmployeeIdFormatSettings[K]) =>
    setDraft(previous => (previous ? { ...previous, [key]: value } : previous));

  async function save() {
    if (!draft) return;
    setSaving(true);
    setMessage(null);
    try {
      await saveEmployeeIdFormat(draft);
      setMessage({ text: t("Saved. New IDs follow this format; existing IDs are not changed."), isError: false });
      refetch();
    } catch (err: unknown) {
      setMessage({ text: err instanceof Error ? err.message : t("Could not save the employee ID format."), isError: true });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <style>{EMPLOYEE_ID_CSS}</style>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <div className="page-title">{t("Employee ID")}</div>
          <div className="page-sub">{t("How new employee IDs are built. IDs already given out never change, except when a temporary worker becomes an employee or worker.")}</div>
        </div>
        <div className="page-actions">
          <button className="btn btn-filled" onClick={save} disabled={saving}>{saving ? t("Saving…") : t("Save")}</button>
        </div>
      </div>
      {message && <div className={`alert ${message.isError ? "alert-error" : "alert-success"}`}>{message.text}</div>}
      <IdFormatCard draft={draft} nextIds={data.next_ids} readOnly={false} onChange={update} />
      <TypeCategoryCard types={data.employment_types} categories={data.categories} mapping={draft.type_categories} readOnly={false}
        onChange={mapping => update("type_categories", mapping)} />
    </div>
  );
}

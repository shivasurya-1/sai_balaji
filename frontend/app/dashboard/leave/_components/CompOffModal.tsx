"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import DateInput from "@/components/shared/DateInput";
import { grantCompOff, useCompOffGrants } from "@/hooks/useCompOff";
import { tr } from "@/lib/i18n/tr";

const STATUS_BADGE: Record<string, string> = { available: "badge-success", used: "badge-neutral", expired: "badge-warning" };
const today = () => new Date().toISOString().slice(0, 10);

/** Admin / Head Office HR grant comp off to one employee for a day worked (requirements: "Admin can grant comp off to an
 * individual employee"), and see past grants with what is left of each. The employee then applies for Comp Off leave. */
export default function CompOffModal({ onClose }: { onClose: () => void }) {
  const [page, setPage] = useState(1);
  const { data, loading, refetch } = useCompOffGrants(page);
  const [form, setForm] = useState({ employee_code: "", work_date: today(), days: "1" as "0.5" | "1", reason: "" });
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);

  async function grant() {
    if (!form.employee_code.trim() || !form.reason.trim()) {
      setMessage({ text: tr("Employee code and reason are required."), isError: true });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const done = await grantCompOff({ ...form, employee_code: form.employee_code.trim(), reason: form.reason.trim() });
      setMessage({ text: done || tr("Comp off granted."), isError: false });
      setForm({ employee_code: "", work_date: today(), days: "1", reason: "" });
      refetch();
    } catch (err: unknown) {
      setMessage({ text: err instanceof Error ? err.message : tr("Could not grant comp off."), isError: true });
    } finally {
      setSaving(false);
    }
  }

  const rows = data?.results ?? [];
  return (
    <Modal title={tr("Comp off")} size="lg" onClose={onClose}>
      <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", alignItems: "end" }}>
        <div className="field-group">
          <label className="field-label">{tr("Employee code")} *</label>
          <input className="field-input" value={form.employee_code} onChange={e => setForm({ ...form, employee_code: e.target.value })} />
        </div>
        <div className="field-group">
          <label className="field-label">{tr("Day worked")} *</label>
          <DateInput className="field-input" value={form.work_date} max={today()} onChange={value => setForm({ ...form, work_date: value })} />
        </div>
        <div className="field-group">
          <label className="field-label">{tr("Comp off")}</label>
          <select className="field-input field-select" value={form.days} onChange={e => setForm({ ...form, days: e.target.value === "0.5" ? "0.5" : "1" })}>
            <option value="1">{tr("Full day")}</option>
            <option value="0.5">{tr("Half day")}</option>
          </select>
        </div>
      </div>
      <div className="field-group" style={{ marginTop: 12 }}>
        <label className="field-label">{tr("Reason")} *</label>
        <input className="field-input" maxLength={255} placeholder={tr("e.g. Worked on Sunday for the slab pour")} value={form.reason}
          onChange={e => setForm({ ...form, reason: e.target.value })} />
        <span style={{ fontSize: 11, color: "var(--on-variant)" }}>{tr("Expires after 60 days if not used. The employee applies for Comp Off leave to use it.")}</span>
      </div>
      <div style={{ display: "flex", gap: 12, alignItems: "center", margin: "12px 0 20px" }}>
        <button className="btn btn-filled" onClick={grant} disabled={saving}>{saving ? tr("Saving…") : tr("Grant comp off")}</button>
        {message && <span style={{ fontSize: 12, color: message.isError ? "var(--error)" : "var(--success)" }}>{message.text}</span>}
      </div>

      {loading ? <p style={{ color: "var(--on-variant)" }}>{tr("Loading…")}</p> : rows.length === 0 ? (
        <p style={{ color: "var(--on-variant)" }}>{tr("No comp off granted yet.")}</p>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr><th>{tr("Employee")}</th><th>{tr("Day worked")}</th><th>{tr("Days")}</th><th>{tr("Left")}</th><th>{tr("Expires")}</th><th>{tr("Status")}</th><th>{tr("Reason")}</th></tr>
            </thead>
            <tbody>
              {rows.map(row => (
                <tr key={row.id}>
                  <td>{row.employee_name} <span style={{ fontSize: 12, color: "var(--on-variant)" }}>{row.employee_code}</span></td>
                  <td>{row.work_date}</td>
                  <td>{row.days}</td>
                  <td>{row.days_left}</td>
                  <td>{row.expires_on ?? "—"}</td>
                  <td><span className={`badge ${STATUS_BADGE[row.status] ?? "badge-neutral"}`}>{tr(row.status === "available" ? "Available" : row.status === "used" ? "Used" : "Expired")}</span></td>
                  <td style={{ fontSize: 12 }}>{row.reason}<div style={{ color: "var(--on-variant)" }}>{row.granted_by}</div></td>
                </tr>
              ))}
            </tbody>
          </table>
          {data && data.total_pages > 1 && (
            <div style={{ display: "flex", justifyContent: "center", gap: 8, marginTop: 12 }}>
              <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>{tr("Previous")}</button>
              <button className="btn btn-ghost btn-sm" disabled={page >= data.total_pages} onClick={() => setPage(p => p + 1)}>{tr("Next")}</button>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}

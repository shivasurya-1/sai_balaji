"use client";

import { useState } from "react";
import { confirmDialog } from "@/components/DialogProvider";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { loanErrorMessage } from "@/hooks/useLoans";
import { releaseHeldPay, usePerformanceHolds, type HeldPayRow } from "@/hooks/usePerformanceHolds";
import { formatRupees as rupees } from "@/lib/loanPreview";

const thisMonth = () => new Date().toISOString().slice(0, 7);

/** Performance pay held back by payroll, per employee, and releasing it into a payroll month. */
export default function HeldPayTab() {
  const t = useT();
  const canEdit = usePermission("payroll.edit");
  const [page, setPage] = useState(1);
  const [month, setMonth] = useState(thisMonth());
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const { data, loading, refetch } = usePerformanceHolds(page);
  const rows = data?.results ?? [];

  async function release(row: HeldPayRow) {
    if (!(await confirmDialog(t("Release ₹{amount} held for {name} into the {month} payroll?", { amount: rupees(row.total_held), name: row.employee_name, month })))) return;
    setBusyId(row.employee);
    setError("");
    try {
      setMessage(await releaseHeldPay(row.employee, month));
      refetch();
    } catch (err: unknown) {
      setError(loanErrorMessage(err, t("Could not release the held pay.")));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div style={{ marginTop: 24 }}>
      {message && <div className="alert alert-success" style={{ marginBottom: 16 }}>{message}</div>}
      {error && <div className="alert alert-error" style={{ marginBottom: 16 }}>{error}</div>}
      <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap", marginBottom: 20, fontSize: 13 }}>
        <span style={{ color: "var(--on-variant)" }}>{t("Pay held back for performance is kept here until you release it.")}</span>
        {canEdit && (
          <label style={{ marginLeft: "auto", display: "flex", gap: 8, alignItems: "center" }}>
            {t("Release into payroll month")}
            <input type="month" className="field-input" style={{ width: 170 }} value={month} onChange={e => setMonth(e.target.value)} />
          </label>
        )}
      </div>
      {loading ? (
        <div style={{ padding: 32, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading…")}</div>
      ) : rows.length === 0 ? (
        <div style={{ padding: 40, textAlign: "center", color: "var(--on-variant)", border: "1.5px dashed var(--outline-v)", borderRadius: "var(--radius)" }}>
          {t("No pay is held at the moment.")}
        </div>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("Employee")}</th>
                <th>{t("Code")}</th>
                <th style={{ textAlign: "right" }}>{t("Months held")}</th>
                <th style={{ textAlign: "right" }}>{t("Held (₹)")}</th>
                {canEdit && <th>{t("Actions")}</th>}
              </tr>
            </thead>
            <tbody>
              {rows.map(row => (
                <tr key={row.employee}>
                  <td>{row.employee_name}</td>
                  <td style={{ fontFamily: "monospace", fontSize: 12 }}>{row.employee_code}</td>
                  <td style={{ textAlign: "right" }}>{row.months}</td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{rupees(row.total_held)}</td>
                  {canEdit && (
                    <td><button className="btn btn-ghost btn-sm" disabled={busyId === row.employee || !month} onClick={() => release(row)}>{t("Release")}</button></td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          {data && data.total_pages > 1 && (
            <div style={{ display: "flex", justifyContent: "center", gap: 8, marginTop: 14 }}>
              <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>{t("Previous")}</button>
              <button className="btn btn-ghost btn-sm" disabled={page >= data.total_pages} onClick={() => setPage(p => p + 1)}>{t("Next")}</button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

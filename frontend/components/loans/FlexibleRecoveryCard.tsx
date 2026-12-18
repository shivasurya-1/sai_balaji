"use client";

import Link from "next/link";
import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { loanErrorMessage, saveCycleRecovery, useCycleFlexibleRecoveries } from "@/hooks/useLoans";
import { usePermission } from "@/hooks/usePermission";
import { formatRupees } from "@/lib/loanPreview";
import type { FlexibleLoanRecovery } from "@/types/loans";
import { LOAN_CSS } from "./loanStyles";

interface FlexibleRecoveryCardProps {
  cycleId: string;
  /** A recovery changed a payslip: reload the totals around this card. */
  onChanged: () => void;
}

interface RecoveryRowProps {
  row: FlexibleLoanRecovery;
  canEdit: boolean;
  isSaving: boolean;
  onSave: (row: FlexibleLoanRecovery, amount: string) => void;
}

/** One loan: the balance, and this month's recovery to type in (0 = nothing this month). */
function RecoveryRow({ row, canEdit, isSaving, onSave }: RecoveryRowProps) {
  const t = useT();
  const [draft, setDraft] = useState(String(Number(row.amount)));
  const isChanged = Number(draft || 0) !== Number(row.amount);
  return (
    <tr>
      <td>
        <Link href={`/dashboard/loans/${row.loan}`}><b>{row.employee_name}</b></Link>
        <div className="ln-muted">{row.employee_code} · {row.loan_type_name} · {t("₹{amount} given", { amount: formatRupees(row.principal_amount) })}</div>
      </td>
      <td className="ln-num">
        <b>₹{formatRupees(row.outstanding_balance)}</b>
        {row.recoverable !== row.outstanding_balance && (
          <div className="ln-muted">{t("₹{amount} can be taken now", { amount: formatRupees(row.recoverable) })}</div>
        )}
      </td>
      <td className="ln-num">
        <input
          className="field-input" type="number" min="0" step="1" max={Number(row.recoverable)} value={draft}
          aria-label={t("Loan recovery this month for {name}", { name: row.employee_name })}
          disabled={!canEdit || isSaving} style={{ maxWidth: 130, textAlign: "right" }}
          onChange={event => setDraft(event.target.value)}
        />
      </td>
      <td className="ln-num">{row.net_pay ? `₹${formatRupees(row.net_pay)}` : "—"}</td>
      <td className="ln-num">
        {canEdit && (
          <button type="button" className="btn btn-outline btn-sm" disabled={!isChanged || isSaving} onClick={() => onSave(row, draft || "0")}>
            {isSaving ? t("Saving…") : t("Save")}
          </button>
        )}
      </td>
    </tr>
  );
}

/** In the payroll run: loans without a fixed EMI, where Admin decides this month's recovery (any amount up to the balance, or none). */
export default function FlexibleRecoveryCard({ cycleId, onChanged }: FlexibleRecoveryCardProps) {
  const t = useT();
  const canEdit = usePermission("payroll.edit");
  const { data, refetch } = useCycleFlexibleRecoveries(cycleId);
  const [savingLoan, setSavingLoan] = useState<string | null>(null);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);
  if (!data || data.rows.length === 0) return null;
  const total = data.rows.reduce((sum, row) => sum + Number(row.amount), 0);
  const isLocked = Boolean(data.lock_reason);

  async function save(row: FlexibleLoanRecovery, amount: string) {
    setSavingLoan(row.loan);
    setMessage(null);
    try {
      await saveCycleRecovery(cycleId, row.loan, amount);
      setMessage({ text: t("Saved. {name}'s payslip is updated.", { name: row.employee_name }), isError: false });
      refetch();
      onChanged();
    } catch (err: unknown) {
      setMessage({ text: loanErrorMessage(err, t("Could not save the recovery.")), isError: true });
    } finally {
      setSavingLoan(null);
    }
  }

  return (
    <div className="card">
      <style>{LOAN_CSS}</style>
      <div className="card-header">
        <div className="card-title"><i className="ti ti-cash" aria-hidden="true" /> {t("Loan recovery this month")}{data.pay_month ? ` · ${data.pay_month}` : ""}</div>
        <b>₹{formatRupees(total)}</b>
      </div>
      <p className="ln-muted" style={{ margin: "0 16px 12px" }}>
        {t("These loans have no fixed EMI. Enter what to recover from this month's salary, or leave 0. It cannot be more than the balance or the net pay, and the balance goes down when this payroll is marked paid.")}
      </p>
      {data.lock_reason && <div className="ln-note is-warn" style={{ margin: "0 16px 12px" }}>{data.lock_reason}</div>}
      {message && <div className={`alert ${message.isError ? "alert-error" : "alert-success"}`} role="status" style={{ margin: "0 16px 12px" }}>{message.text}</div>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>{t("Employee")}</th>
              <th className="ln-num">{t("Outstanding")}</th>
              <th className="ln-num">{t("Recover this month (₹)")}</th>
              <th className="ln-num">{t("Net pay")}</th>
              <th><span className="sr-only">{t("Actions")}</span></th>
            </tr>
          </thead>
          <tbody>
            {data.rows.map(row => (
              <RecoveryRow key={`${row.loan}-${row.amount}`} row={row} canEdit={canEdit && !isLocked} isSaving={savingLoan === row.loan} onSave={save} />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

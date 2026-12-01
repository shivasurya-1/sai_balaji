"use client";

import { useState } from "react";
import { askForLoan, cancelLoanRequest, loanErrorMessage, useMyLoanRequests } from "@/hooks/useLoans";
import { tr } from "@/lib/i18n/tr";

const STATUS_TEXT: Record<string, string> = { pending: "Waiting", approved: "Approved", rejected: "Declined", cancelled: "Cancelled" };

/** The employee's loan / salary advance requests, and a form to ask for one. Admin decides and sets the monthly repayment;
 * an approved loan is recovered through payroll. */
export default function LoanRequestsCard({ isReadOnly }: { isReadOnly: boolean }) {
  const { data, refetch } = useMyLoanRequests();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ amount: "", installment: "", reason: "" });
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);
  const rows = data?.results ?? [];

  async function submit() {
    if (!(Number(form.amount) > 0) || !form.reason.trim()) {
      setMessage({ text: tr("Give the amount and what it is for."), isError: true });
      return;
    }
    setBusy(true);
    setMessage(null);
    try {
      await askForLoan({ amount: form.amount, reason: form.reason.trim(), requested_installment: form.installment || null });
      setForm({ amount: "", installment: "", reason: "" });
      setOpen(false);
      setMessage({ text: tr("Request sent. Admin will decide and set the monthly repayment."), isError: false });
      refetch();
    } catch (err: unknown) {
      setMessage({ text: loanErrorMessage(err, tr("Could not send the request.")), isError: true });
    } finally {
      setBusy(false);
    }
  }

  async function cancel(id: string) {
    try {
      await cancelLoanRequest(id);
      refetch();
    } catch (err: unknown) {
      setMessage({ text: loanErrorMessage(err, tr("Could not cancel the request.")), isError: true });
    }
  }

  return (
    <div className="ess-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <div>
          <h2>{tr("Loan / salary advance")}</h2>
          <p>{tr("Ask for a loan or advance. Once approved, the monthly repayment is deducted from your salary.")}</p>
        </div>
        {!isReadOnly && !open && <button className="rvbtn pri" type="button" onClick={() => setOpen(true)}>{tr("Ask for a loan or advance")}</button>}
      </div>
      {message && <div className={`alert ${message.isError ? "alert-error" : "alert-success"}`} style={{ margin: "8px 0" }}>{message.text}</div>}
      {open && (
        <div style={{ display: "grid", gap: 8, gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", margin: "8px 0" }}>
          <input className="field-input" type="number" min={1} placeholder={tr("Amount (₹)")} value={form.amount} onChange={e => setForm({ ...form, amount: e.target.value })} />
          <input className="field-input" type="number" min={1} placeholder={tr("Monthly repayment you propose (₹, optional)")} value={form.installment}
            onChange={e => setForm({ ...form, installment: e.target.value })} />
          <input className="field-input" maxLength={255} placeholder={tr("What is it for?")} value={form.reason} onChange={e => setForm({ ...form, reason: e.target.value })} />
          <div style={{ display: "flex", gap: 8 }}>
            <button className="rvbtn pri" type="button" disabled={busy} onClick={submit}>{busy ? tr("Sending…") : tr("Send request")}</button>
            <button className="rvbtn ghost" type="button" onClick={() => setOpen(false)}>{tr("Cancel")}</button>
          </div>
        </div>
      )}
      <div className="ess-list">
        {rows.length === 0 && <div className="ess-row"><div><b>{tr("No loan or advance requests")}</b></div></div>}
        {rows.map(row => (
          <div key={row.id} className="ess-row">
            <div>
              <b>₹{Number(row.amount).toLocaleString("en-IN")} · {row.reason}</b>
              <small>
                {row.status === "approved" && row.monthly_installment ? tr("₹{amount} a month from your salary", { amount: Number(row.monthly_installment).toLocaleString("en-IN") }) : ""}
                {row.decision_note ? ` ${row.decision_note}` : ""}
              </small>
            </div>
            <span style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <span className={`state${row.status === "approved" ? " ok" : ""}`}>{tr(STATUS_TEXT[row.status] ?? row.status).toUpperCase()}</span>
              {!isReadOnly && row.status === "pending" && <button className="rvbtn ghost" type="button" onClick={() => cancel(row.id)}>{tr("Cancel")}</button>}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

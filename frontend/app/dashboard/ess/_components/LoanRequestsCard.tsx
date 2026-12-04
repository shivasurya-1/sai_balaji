"use client";

import { useMemo, useState } from "react";
import { askForLoan, cancelLoanRequest, loanErrorMessage, useMyLoanRequests, useMyLoans } from "@/hooks/useLoans";
import { tr } from "@/lib/i18n/tr";
import { buildLoanSchedulePreview, formatRupees } from "@/lib/loanPreview";
import MyLoanScheduleList from "./MyLoanScheduleList";

const STATUS_TEXT: Record<string, string> = {
  pending: "Waiting",
  approved: "Approved",
  rejected: "Declined",
  cancelled: "Cancelled",
};

const ESS_STEPS = [
  "1. Submit request",
  "2. Admin reviews & sets EMI",
  "3. EMI schedule created",
  "4. Recovered in payroll",
] as const;

/** Employee self-service Loans & Advances card: step guide, request submission with live estimate, request log, and active loan schedules. */
export default function LoanRequestsCard({ isReadOnly }: { isReadOnly: boolean }) {
  const { data, refetch } = useMyLoanRequests();
  const loansQuery = useMyLoans();
  const [section, setSection] = useState<"requests" | "loans">("requests");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ amount: "", installment: "", reason: "" });
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);

  const rows = data?.results ?? [];
  const myLoans = Array.isArray(loansQuery.data) ? loansQuery.data : [];
  const hasPending = rows.some(row => row.status === "pending");

  const estimate = useMemo(() => {
    const amount = Number(form.amount);
    const installment = Number(form.installment);
    if (!(amount > 0) || !(installment > 0) || installment > amount) return null;
    return buildLoanSchedulePreview({
      principal: amount,
      disbursementDate: new Date().toISOString().slice(0, 10),
      interestType: "none",
      annualRate: 0,
      monthlyInstallment: installment,
      tenureMonths: null,
    });
  }, [form.amount, form.installment]);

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
      setMessage({ text: tr("Request cancelled."), isError: false });
      refetch();
    } catch (err: unknown) {
      setMessage({ text: loanErrorMessage(err, tr("Could not cancel the request.")), isError: true });
    }
  }

  return (
    <div className="ess-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 10, flexWrap: "wrap" }}>
        <div>
          <h2>{tr("Loans & salary advances")}</h2>
          <p>{tr("Request a loan or advance, track approval decisions, and view your monthly payroll EMI schedule.")}</p>
        </div>
        {!isReadOnly && !open && (
          <button
            className="rvbtn pri"
            type="button"
            disabled={hasPending}
            title={hasPending ? tr("You already have a request waiting for a decision.") : undefined}
            onClick={() => { setOpen(true); setSection("requests"); }}
          >
            {tr("Ask for a loan or advance")}
          </button>
        )}
      </div>

      {/* Compact 4-step process strip */}
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap", margin: "10px 0 12px" }}>
        {ESS_STEPS.map(label => (
          <span
            key={label}
            style={{
              fontSize: 11.5,
              fontWeight: 600,
              padding: "4px 10px",
              borderRadius: 999,
              background: "var(--bg-low)",
              border: "1px solid var(--outline-v)",
              color: "var(--on-variant)",
            }}
          >
            {tr(label)}
          </span>
        ))}
      </div>

      {message && (
        <div className={`alert ${message.isError ? "alert-error" : "alert-success"}`} style={{ margin: "8px 0 12px" }}>
          {message.text}
        </div>
      )}

      {open && (
        <div style={{ padding: 12, borderRadius: 10, border: "1px solid var(--outline-v)", background: "var(--bg-low)", marginBottom: 14 }}>
          <div style={{ display: "grid", gap: 10, gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))", marginBottom: 10 }}>
            <input
              className="field-input"
              type="number"
              min={1}
              placeholder={tr("Amount (₹) *")}
              value={form.amount}
              onChange={e => setForm({ ...form, amount: e.target.value })}
            />
            <input
              className="field-input"
              type="number"
              min={1}
              placeholder={tr("Proposed monthly EMI (₹, optional)")}
              value={form.installment}
              onChange={e => setForm({ ...form, installment: e.target.value })}
            />
            <input
              className="field-input"
              maxLength={255}
              placeholder={tr("What is it for? *")}
              value={form.reason}
              onChange={e => setForm({ ...form, reason: e.target.value })}
            />
          </div>
          {estimate && (
            <div style={{ fontSize: 12, color: "var(--on-variant)", marginBottom: 10 }}>
              {tr("Estimated repayment: {months} months (last instalment ₹{last}). Final EMI is confirmed by Admin on approval.", {
                months: estimate.tenureMonths,
                last: formatRupees(estimate.rows[estimate.rows.length - 1]?.total ?? 0),
              })}
            </div>
          )}
          <div style={{ display: "flex", gap: 8 }}>
            <button className="rvbtn pri" type="button" disabled={busy} onClick={submit}>
              {busy ? tr("Sending…") : tr("Send request")}
            </button>
            <button className="rvbtn ghost" type="button" onClick={() => setOpen(false)}>
              {tr("Cancel")}
            </button>
          </div>
        </div>
      )}

      {/* Sub-tabs: Requests vs Active & Past Loans */}
      <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
        <button
          type="button"
          className={`rvbtn ${section === "requests" ? "pri" : "ghost"}`}
          onClick={() => setSection("requests")}
        >
          {tr("My Requests")} ({rows.length})
        </button>
        <button
          type="button"
          className={`rvbtn ${section === "loans" ? "pri" : "ghost"}`}
          onClick={() => setSection("loans")}
        >
          {tr("My Loans & EMI Schedule")} ({myLoans.length})
        </button>
      </div>

      {section === "requests" ? (
        <div className="ess-list">
          {rows.length === 0 && (
            <div className="ess-row">
              <div>
                <b>{tr("No loan or advance requests")}</b>
                <small>{tr("Click 'Ask for a loan or advance' above to submit a new request.")}</small>
              </div>
            </div>
          )}
          {rows.map(row => (
            <div key={row.id} className="ess-row">
              <div>
                <b>₹{formatRupees(row.amount)} · {row.reason}</b>
                <small>
                  {tr("Submitted {date}", { date: row.created_at.slice(0, 10) })}
                  {row.status === "approved" && row.monthly_installment
                    ? ` · ${tr("Approved EMI ₹{amount}/mo", { amount: formatRupees(row.monthly_installment) })}`
                    : row.requested_installment
                      ? ` · ${tr("Proposed ₹{amount}/mo", { amount: formatRupees(row.requested_installment) })}`
                      : ""}
                  {row.decided_by_name ? ` · ${tr("Decided by {name}", { name: row.decided_by_name })}` : ""}
                  {row.decision_note ? ` — ${row.decision_note}` : ""}
                </small>
              </div>
              <span style={{ display: "flex", gap: 8, alignItems: "center" }}>
                <span className={`state${row.status === "approved" ? " ok" : ""}`}>
                  {tr(STATUS_TEXT[row.status] ?? row.status).toUpperCase()}
                </span>
                {!isReadOnly && row.status === "pending" && (
                  <button className="rvbtn ghost" type="button" onClick={() => cancel(row.id)}>
                    {tr("Cancel")}
                  </button>
                )}
              </span>
            </div>
          ))}
        </div>
      ) : (
        <MyLoanScheduleList loans={myLoans} />
      )}
    </div>
  );
}

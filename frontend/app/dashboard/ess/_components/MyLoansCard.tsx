"use client";

// The employee's own loans and advances, as recorded by Admin: what is paid, what is left, what comes next, and every payment so
// far. View only. Nothing is shown to someone without a loan, or while a loan is still being discussed with management.

import { useState } from "react";
import { downloadMyLoanStatement, loanErrorMessage, useMyLoans } from "@/hooks/useLoans";
import { formatDate } from "@/lib/formatDate";
import { tr } from "@/lib/i18n/tr";
import { formatRupees } from "@/lib/loanPreview";
import type { LoanStatus, LoanTransaction, MyLoan } from "@/types/loans";

const STATUS: Record<LoanStatus, string> = { active: "Running", closed: "Repaid", foreclosed: "Closed" };
const KIND_ICON: Record<LoanTransaction["kind"], { icon: string; color: string }> = {
  given: { icon: "ti-cash", color: "var(--info)" },
  payroll: { icon: "ti-report-money", color: "var(--ok)" },
  payment: { icon: "ti-cash-banknote", color: "var(--ok)" },
  voided: { icon: "ti-ban", color: "var(--muted)" },
  missed: { icon: "ti-alert-triangle", color: "var(--crit)" },
  settled: { icon: "ti-circle-check", color: "var(--ok)" },
};

function Timeline({ entries }: { entries: LoanTransaction[] }) {
  return (
    <div className="ess-list">
      {[...entries].reverse().map(entry => {
        const amount = Number(entry.given) || Number(entry.paid);
        return (
          <div key={entry.id} className="ess-row">
            <div style={{ display: "flex", gap: 10 }}>
              <i className={`ti ${KIND_ICON[entry.kind].icon}`} style={{ color: KIND_ICON[entry.kind].color, fontSize: 17 }} aria-hidden="true" />
              <div>
                <b>{entry.title}</b>
                <small>{formatDate(entry.date)}{entry.detail ? ` · ${entry.detail}` : ""}</small>
              </div>
            </div>
            <div style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
              <b style={entry.kind === "voided" ? { textDecoration: "line-through", color: "var(--muted)" } : undefined}>{amount ? `₹${formatRupees(amount)}` : "—"}</b>
              <small>{tr("Principal left ₹{amount}", { amount: formatRupees(entry.balance) })}</small>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Upcoming({ loan }: { loan: MyLoan }) {
  let left = Number(loan.totals.left);
  return (
    <div className="ess-list">
      {loan.schedule.filter(row => row.status === "pending").map(row => {
        left -= Number(row.emi_amount);
        return (
          <div key={row.id} className="ess-row">
            <div><b>{formatDate(row.due_date)}</b><small>{row.deducted_in_cycle ? tr("On the payroll being prepared") : tr("From that month's salary")}</small></div>
            <div style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
              <b>₹{formatRupees(row.emi_amount)}</b><small>{tr("Balance after it ₹{amount}", { amount: formatRupees(Math.max(0, left)) })}</small>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function LoanPanel({ loan }: { loan: MyLoan }) {
  const [view, setView] = useState<"timeline" | "upcoming">("timeline");
  const [error, setError] = useState("");
  const { totals } = loan;
  const payable = Number(totals.payable);
  const percent = payable > 0 ? Math.min(100, Math.round((Number(totals.paid) / payable) * 100)) : 0;
  const isActive = loan.status === "active";

  async function statement() {
    setError("");
    try {
      await downloadMyLoanStatement(loan.id);
    } catch (err: unknown) {
      setError(loanErrorMessage(err, tr("The statement could not be downloaded. Try again.")));
    }
  }

  return (
    <div className="ess-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 10, flexWrap: "wrap" }}>
        <div>
          <h2>{loan.loan_type_name} · ₹{formatRupees(loan.principal_amount)}</h2>
          <p style={{ fontSize: 11, color: "var(--muted)", margin: "4px 0 14px" }}>
            {tr("Given on {date}", { date: formatDate(loan.disbursement_date) })}
            {" · "}{loan.interest_type === "none" ? tr("without interest") : tr("{rate}% interest a year", { rate: Number(loan.interest_rate) })}
            {" · "}{tr(STATUS[loan.status])}
          </p>
        </div>
        <button type="button" className="rvbtn ghost" onClick={statement}>{tr("Download statement")}</button>
      </div>
      {error && <div className="alert alert-error" role="alert" style={{ marginBottom: 12 }}>{error}</div>}
      <div className="ess-metrics ess-metrics-3">
        <article className="ess-metric"><i>{tr("PAID SO FAR")}</i><b>₹{formatRupees(totals.paid)}</b><span>{tr("{percent}% of ₹{total}", { percent, total: formatRupees(totals.payable) })}</span></article>
        <article className="ess-metric">
          <i>{tr("BALANCE")}</i><b>₹{formatRupees(totals.left)}</b>
          <span>{totals.instalments_left === 1 ? tr("1 month left") : tr("{count} months left", { count: totals.instalments_left })}</span>
        </article>
        <article className="ess-metric">
          <i>{isActive ? tr("NEXT DEDUCTION") : tr("CLOSED ON")}</i><b>{isActive ? `₹${formatRupees(totals.next_amount)}` : formatDate(loan.closed_on) || "—"}</b>
          <span>{isActive && totals.next_due_date ? formatDate(totals.next_due_date) : ""}</span>
        </article>
      </div>
      <div role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} aria-label={tr("Repaid")}
        style={{ height: 7, borderRadius: 999, background: "var(--sunken)", overflow: "hidden", margin: "12px 0" }}>
        <div style={{ width: `${percent}%`, height: "100%", background: "var(--ok)" }} />
      </div>
      {isActive && (
        <div style={{ display: "flex", gap: 8, marginBottom: 6 }}>
          <button type="button" className={`rvbtn ${view === "timeline" ? "pri" : "ghost"}`} aria-pressed={view === "timeline"} onClick={() => setView("timeline")}>{tr("Payment timeline")}</button>
          <button type="button" className={`rvbtn ${view === "upcoming" ? "pri" : "ghost"}`} aria-pressed={view === "upcoming"} onClick={() => setView("upcoming")}>{tr("Coming deductions")}</button>
        </div>
      )}
      {isActive && view === "upcoming" ? <Upcoming loan={loan} /> : <Timeline entries={loan.transactions} />}
    </div>
  );
}

export default function MyLoansCard() {
  const { data } = useMyLoans();
  if (!Array.isArray(data) || data.length === 0) return null;
  return (
    <section className="ess-page" aria-label={tr("Loans & Advances")}>
      <div className="ess-pagehead">
        <div>
          <h2>{tr("Loans & Advances")}</h2>
          <p>{tr("What you have repaid and what is left. Speak to management if anything looks wrong.")}</p>
        </div>
      </div>
      {data.map(loan => <LoanPanel key={loan.id} loan={loan} />)}
    </section>
  );
}

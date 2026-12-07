"use client";

import { useState } from "react";
import { tr } from "@/lib/i18n/tr";
import { formatRupees } from "@/lib/loanPreview";
import type { EmiStatus, EmployeeLoanDetail, LoanStatus } from "@/types/loans";

const LOAN_STATUS: Record<LoanStatus, string> = {
  active: "Active",
  closed: "Repaid",
  foreclosed: "Closed early",
};

const EMI_LABEL: Record<EmiStatus, string> = {
  pending: "Pending",
  deducted: "Deducted",
  skipped: "Skipped",
  deferred: "Postponed",
};

/** Displays the signed-in employee's loans with recovery progress and expandable EMI schedule. */
export default function MyLoanScheduleList({ loans }: { loans: EmployeeLoanDetail[] }) {
  const [openId, setOpenId] = useState<string | null>(null);

  if (loans.length === 0) {
    return (
      <div className="ess-list">
        <div className="ess-row">
          <div>
            <b>{tr("No active or past loans")}</b>
            <small>{tr("Approved loans and salary advances appear here with their monthly payroll schedule.")}</small>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {loans.map(loan => {
        const principal = Number(loan.principal_amount);
        const recovered = Number(loan.recovered_amount);
        const pct = principal > 0 ? Math.min(100, Math.round((recovered / principal) * 100)) : 0;
        const isOpen = openId === loan.id;
        const nextEmi = loan.schedule.find(item => item.status === "pending");

        return (
          <div
            key={loan.id}
            style={{
              border: "1px solid var(--outline-v)",
              borderRadius: 10,
              padding: 12,
              background: "var(--surface)",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 10, flexWrap: "wrap" }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: 13.5, color: "var(--on-bg)" }}>
                  {loan.loan_type_name} · ₹{formatRupees(loan.principal_amount)}
                </div>
                <div style={{ fontSize: 12, color: "var(--on-variant)", marginTop: 2 }}>
                  {tr("Disbursed {date}", { date: loan.disbursement_date })}
                  {loan.monthly_installment ? ` · ₹${formatRupees(loan.monthly_installment)}/mo` : ` · ${loan.tenure_months} ${tr("EMIs")}`}
                  {nextEmi ? ` · ${tr("Next due {date}", { date: nextEmi.due_date })}` : ""}
                </div>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span className={`state${loan.status === "closed" ? " ok" : ""}`}>
                  {tr(LOAN_STATUS[loan.status]).toUpperCase()}
                </span>
                <button
                  type="button"
                  className="rvbtn ghost"
                  onClick={() => setOpenId(isOpen ? null : loan.id)}
                >
                  {isOpen ? tr("Hide schedule") : tr("EMI schedule")}
                </button>
              </div>
            </div>

            <div style={{ marginTop: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 4 }}>
                <span style={{ color: "var(--on-variant)" }}>
                  {tr("Recovered")}: <b>₹{formatRupees(loan.recovered_amount)}</b>
                </span>
                <span style={{ color: "var(--on-variant)" }}>
                  {tr("Outstanding")}: <b>₹{formatRupees(loan.outstanding_balance)}</b> ({pct}%)
                </span>
              </div>
              <div style={{ height: 6, borderRadius: 999, background: "var(--bg-low)", overflow: "hidden" }}>
                <div style={{ width: `${pct}%`, height: "100%", background: "var(--success)", borderRadius: 999 }} />
              </div>
            </div>

            {isOpen && (
              <div style={{ overflowX: "auto", marginTop: 12 }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>{tr("Due Date")}</th>
                      <th style={{ textAlign: "right" }}>{tr("Principal (₹)")}</th>
                      <th style={{ textAlign: "right" }}>{tr("Interest (₹)")}</th>
                      <th style={{ textAlign: "right" }}>{tr("EMI (₹)")}</th>
                      <th>{tr("Status")}</th>
                      <th>{tr("Payroll Period")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {loan.schedule.map(row => {
                      const isReserved = row.status === "pending" && Boolean(row.deducted_in_cycle);
                      return (
                        <tr key={row.id}>
                          <td>{row.installment_number}</td>
                          <td style={{ whiteSpace: "nowrap" }}>{row.due_date}</td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{formatRupees(row.principal_component)}</td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{formatRupees(row.interest_component)}</td>
                          <td style={{ textAlign: "right", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>{formatRupees(row.emi_amount)}</td>
                          <td>
                            <span className={`badge ${isReserved ? "badge-info" : row.status === "deducted" ? "badge-success" : row.status === "pending" ? "badge-neutral" : "badge-warning"}`}>
                              {isReserved ? tr("In Payroll Cycle") : tr(EMI_LABEL[row.status])}
                            </span>
                          </td>
                          <td style={{ fontSize: 12 }}>{row.cycle_label || "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

"use client";

import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";
import { formatRupees } from "@/lib/loanPreview";
import type { EmployeeLoan, LoanStatus } from "@/types/loans";

const STATUS: Record<LoanStatus, { label: string; badge: string }> = {
  active: { label: "Active", badge: "badge-success" },
  closed: { label: "Repaid", badge: "badge-neutral" },
  foreclosed: { label: "Closed early", badge: "badge-warning" },
};

interface LoansTableProps {
  rows: EmployeeLoan[];
  onOpen: (loanId: string) => void;
}

/** One line per loan: what was given, what comes next, and how much is paid and left. */
export default function LoansTable({ rows, onOpen }: LoansTableProps) {
  const t = useT();
  return (
    <table className="data-table">
      <thead>
        <tr>
          <th>{t("Employee")}</th>
          <th>{t("Type")}</th>
          <th>{t("Disbursed")}</th>
          <th style={{ textAlign: "right" }}>{t("Amount given (₹)")}</th>
          <th style={{ textAlign: "right" }}>{t("Next deduction")}</th>
          <th style={{ minWidth: 190 }}>{t("Recovered and outstanding")}</th>
          <th>{t("Status")}</th>
          <th style={{ textAlign: "right" }}>{t("Details")}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(loan => {
          const payable = Number(loan.totals.payable);
          const pct = payable > 0 ? Math.min(100, Math.round((Number(loan.totals.paid) / payable) * 100)) : 0;
          return (
            <tr key={loan.id} style={{ cursor: "pointer" }} onClick={() => onOpen(loan.id)}>
              <td>
                <div style={{ fontWeight: 600 }}>{loan.employee_name}</div>
                <span style={{ fontFamily: "monospace", fontSize: 11.5, color: "var(--on-variant)" }}>{loan.employee_code}</span>
              </td>
              <td>
                <div>{loan.loan_type_name}</div>
                {loan.interest_type && loan.interest_type !== "none" && (
                  <span style={{ fontSize: 11.5, color: "var(--on-variant)" }}>
                    {t(loan.interest_type === "simple" ? "{rate}% flat" : "{rate}% on the balance", { rate: Number(loan.interest_rate) })}
                  </span>
                )}
              </td>
              <td style={{ whiteSpace: "nowrap" }}>{formatDate(loan.disbursement_date)}</td>
              <td style={{ textAlign: "right", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                ₹{formatRupees(loan.principal_amount)}
              </td>
              <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums", fontSize: 12.5 }}>
                {loan.repayment_mode === "flexible" ? (
                  <span style={{ color: "var(--on-variant)" }}>{loan.status === "active" ? t("Entered each payroll") : "—"}</span>
                ) : loan.totals.next_due_date ? (
                  <>
                    <b>₹{formatRupees(loan.totals.next_amount)}</b>
                    <div style={{ fontSize: 11.5, color: "var(--on-variant)" }}>{formatDate(loan.totals.next_due_date)}</div>
                  </>
                ) : "—"}
              </td>
              <td>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11.5, marginBottom: 4 }}>
                  <span style={{ color: "var(--on-variant)" }}>₹{formatRupees(loan.totals.paid)} {t("recovered")} · ₹{formatRupees(loan.totals.left)} {t("outstanding")}</span>
                  <span style={{ fontWeight: 700, color: "var(--success)" }}>{pct}%</span>
                </div>
                <div style={{ height: 6, borderRadius: 999, background: "var(--bg-low)", overflow: "hidden" }}>
                  <div style={{ width: `${pct}%`, height: "100%", background: "var(--success)", borderRadius: 999 }} />
                </div>
              </td>
              <td>
                <span className={`badge ${STATUS[loan.status].badge}`}>{t(STATUS[loan.status].label)}</span>
                {loan.totals.months_missed > 0 && (
                  <div style={{ fontSize: 11.5, color: "var(--error)", marginTop: 3 }}>{loan.totals.months_missed === 1 ? t("1 month not paid") : t("{count} months not paid", { count: loan.totals.months_missed })}</div>
                )}
              </td>
              <td style={{ textAlign: "right" }}>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={e => { e.stopPropagation(); onOpen(loan.id); }}
                >
                  {t("Open")}
                </button>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

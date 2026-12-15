"use client";

import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";
import { formatRupees, type LoanSchedulePreview } from "@/lib/loanPreview";

interface LoanPreviewTableProps {
  employeeLabel: string;
  preview: LoanSchedulePreview;
}

/** Totals and the month-by-month plan of a loan that is being agreed. */
export default function LoanPreviewTable({ employeeLabel, preview }: LoanPreviewTableProps) {
  const t = useT();
  return (
    <div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(135px, 1fr))", gap: 10, marginBottom: 14 }}>
        <div style={{ padding: 10, borderRadius: 8, background: "var(--bg-low)", border: "1px solid var(--outline-v)" }}>
          <div style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Employee")}</div>
          <div style={{ fontSize: 13, fontWeight: 700 }}>{employeeLabel}</div>
        </div>
        <div style={{ padding: 10, borderRadius: 8, background: "var(--bg-low)", border: "1px solid var(--outline-v)" }}>
          <div style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Principal")}</div>
          <div style={{ fontSize: 13, fontWeight: 700 }}>₹{formatRupees(preview.totalPrincipal)}</div>
        </div>
        <div style={{ padding: 10, borderRadius: 8, background: "var(--bg-low)", border: "1px solid var(--outline-v)" }}>
          <div style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Total Interest")}</div>
          <div style={{ fontSize: 13, fontWeight: 700 }}>₹{formatRupees(preview.totalInterest)}</div>
        </div>
        <div style={{ padding: 10, borderRadius: 8, background: "var(--bg-low)", border: "1px solid var(--outline-v)" }}>
          <div style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("Total Payable")}</div>
          <div style={{ fontSize: 13, fontWeight: 700, color: "var(--primary)" }}>
            ₹{formatRupees(preview.totalPayable)} ({preview.tenureMonths} {t("EMIs")})
          </div>
        </div>
      </div>

      <div style={{ maxHeight: 280, overflowY: "auto", border: "1px solid var(--outline-v)", borderRadius: 8 }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>#</th>
              <th>{t("Due Date")}</th>
              <th style={{ textAlign: "right" }}>{t("Principal (₹)")}</th>
              <th style={{ textAlign: "right" }}>{t("Interest (₹)")}</th>
              <th style={{ textAlign: "right" }}>{t("EMI (₹)")}</th>
              <th style={{ textAlign: "right" }}>{t("Balance After (₹)")}</th>
            </tr>
          </thead>
          <tbody>
            {preview.rows.map(row => (
              <tr key={row.installmentNumber}>
                <td>{row.installmentNumber}</td>
                <td style={{ whiteSpace: "nowrap" }}>{formatDate(row.dueDate)}</td>
                <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{formatRupees(row.principal)}</td>
                <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{formatRupees(row.interest)}</td>
                <td style={{ textAlign: "right", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>{formatRupees(row.total)}</td>
                <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{formatRupees(row.balanceAfter)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

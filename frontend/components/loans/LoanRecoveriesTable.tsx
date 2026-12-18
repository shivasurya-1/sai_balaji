"use client";

import { useT } from "@/hooks/useI18n";
import { formatRupees } from "@/lib/loanPreview";
import type { EmployeeLoanDetail } from "@/types/loans";

/** A loan without a fixed EMI: what each payroll recovered, by pay month. */
export default function LoanRecoveriesTable({ loan }: { loan: EmployeeLoanDetail }) {
  const t = useT();
  const rows = loan.schedule.filter(row => row.status === "deducted" || row.status === "pending")
    .sort((first, second) => first.due_date.localeCompare(second.due_date));
  if (rows.length === 0) {
    return <div className="ln-empty"><i className="ti ti-calendar-stats" aria-hidden="true" />{t("Nothing recovered through payroll yet. Enter a recovery in the payroll run's Earnings & deductions step.")}</div>;
  }
  return (
    <div className="ln-scroll">
      <p className="ln-muted">{t("Recovered ₹{paid} through payroll · ₹{left} outstanding. Repayments made directly, with the running balance, are under Transactions.", { paid: formatRupees(loan.totals.paid_through_payroll), left: formatRupees(loan.totals.left) })}</p>
      <table className="data-table">
        <thead>
          <tr>
            <th>{t("Pay month")}</th>
            <th className="ln-num">{t("Recovered (₹)")}</th>
            <th>{t("Status")}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(row => {
            const isPaid = row.status === "deducted";
            return (
              <tr key={row.id}>
                <td>{row.pay_month || row.due_date.slice(0, 7)}</td>
                <td className="ln-num"><b>{formatRupees(row.emi_amount)}</b></td>
                <td>
                  <span className={`badge ${isPaid ? "badge-success" : "badge-info"}`}>{isPaid ? t("Recovered") : t("On a payroll not paid yet")}</span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

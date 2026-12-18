"use client";

import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";
import { formatRupees } from "@/lib/loanPreview";
import type { EmployeeLoanDetail, LoanStatus } from "@/types/loans";

const STATUS: Record<LoanStatus, { label: string; badge: string }> = {
  active: { label: "Running", badge: "badge-info" },
  closed: { label: "Closed", badge: "badge-success" },
  foreclosed: { label: "Closed early", badge: "badge-warning" },
};

/** Where the loan stands today: to repay, paid, left, and what comes next. */
export default function LoanOverview({ loan }: { loan: EmployeeLoanDetail }) {
  const t = useT();
  const { totals } = loan;
  const isFlexible = loan.repayment_mode === "flexible";
  const payable = Number(totals.payable);
  const percent = payable > 0 ? Math.min(100, Math.round((Number(totals.paid) / payable) * 100)) : 0;
  const interest = loan.interest_type === "none" ? t("Without interest")
    : t(loan.interest_type === "simple" ? "{rate}% a year, flat" : "{rate}% a year, on the balance", { rate: Number(loan.interest_rate) });
  return (
    <section className="ln-card">
      <div className="ln-facts">
        <div className="ln-fact"><span>{t("Amount given")}</span><b>₹{formatRupees(loan.principal_amount)}</b><small>{formatDate(loan.disbursement_date)}</small></div>
        <div className="ln-fact"><span>{t("Total to repay")}</span><b>₹{formatRupees(totals.payable)}</b><small>{interest}</small></div>
        <div className="ln-fact is-ok">
          <span>{t("Paid till date")}</span><b>₹{formatRupees(totals.paid)}</b>
          <small>{Number(totals.paid_outside) > 0 ? t("₹{amount} paid directly", { amount: formatRupees(totals.paid_outside) }) : t("through payroll")}</small>
        </div>
        <div className="ln-fact is-brand"><span>{t("Balance")}</span><b>₹{formatRupees(totals.left)}</b><small>{isFlexible ? t("outstanding") : totals.instalments_left === 1 ? t("1 month left") : t("{count} months left", { count: totals.instalments_left })}</small></div>
        {isFlexible && loan.status === "active" ? (
          <div className="ln-fact"><span>{t("Recovery")}</span><b>{t("As entered")}</b><small>{t("at each payroll run")}</small></div>
        ) : <div className="ln-fact">
          <span>{loan.status === "active" ? t("Next deduction") : t("Closed on")}</span>
          <b>{loan.status === "active" ? `₹${formatRupees(totals.next_amount)}` : formatDate(loan.closed_on) || "—"}</b>
          <small>{loan.status === "active" && totals.next_due_date ? formatDate(totals.next_due_date) : ""}</small>
        </div>}
      </div>
      <div className="ln-bar" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} aria-label={t("Repaid")}><i style={{ width: `${percent}%` }} /></div>
      <div className="ln-actions" style={{ alignItems: "center" }}>
        <span className={`badge ${STATUS[loan.status].badge}`}>{t(STATUS[loan.status].label)}</span>
        {totals.months_missed > 0 && <span className="badge badge-error">{totals.months_missed === 1 ? t("1 month not paid") : t("{count} months not paid", { count: totals.months_missed })}</span>}
        <span className="ln-muted">{t("{percent}% repaid", { percent })}{loan.approved_by_name ? ` · ${t("Recorded by {name}", { name: loan.approved_by_name })}` : ""}{loan.notes ? ` · ${loan.notes}` : ""}</span>
      </div>
    </section>
  );
}

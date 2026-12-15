"use client";

import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";
import { formatRupees } from "@/lib/loanPreview";
import type { LoanChangePreview } from "@/types/loans";

interface PlanPreviewProps {
  preview: LoanChangePreview | null;
  /** True while the amount on screen is not checked yet; older figures are never shown for a new amount. */
  loading: boolean;
  /** Why the change is not possible (more than the balance, more than the pay ...). */
  error: string | null;
}

function changeInMonths(t: ReturnType<typeof useT>, difference: number): string {
  if (difference === 0) return t("Same number of months");
  const count = Math.abs(difference);
  if (difference > 0) return count === 1 ? t("1 month longer") : t("{count} months longer", { count });
  return count === 1 ? t("1 month shorter") : t("{count} months shorter", { count });
}

/** Before and after a change, worked out by the server exactly as it would be saved, and the new month-by-month plan. */
export default function PlanPreview({ preview, loading, error }: PlanPreviewProps) {
  const t = useT();
  if (loading) {
    return <p className="ln-note ln-block" role="status"><i className="ti ti-loader-2 animate-spin" aria-hidden="true" /> {t("Checking the amount and working out the new plan…")}</p>;
  }
  if (error) {
    return <div className="alert alert-error ln-block" role="alert"><i className="ti ti-alert-triangle" aria-hidden="true" /><div>{error}</div></div>;
  }
  if (!preview) return null;
  const { before, after, plan } = preview;
  const usual = (plan[1] ?? plan[0])?.amount;   // the changed month and the last one stand out from it
  const isLastDifferent = plan.length > 1 && after.last_amount !== null && after.last_amount !== plan[plan.length - 2].amount;
  const rows: { label: string; from: string; to: string }[] = [
    { label: t("Months left"), from: String(before.months_left), to: String(after.months_left) },
    { label: t("Last deduction"), from: formatDate(before.last_due_date) || "—", to: formatDate(after.last_due_date) || "—" },
    { label: t("Balance to repay"), from: `₹${formatRupees(before.left)}`, to: `₹${formatRupees(after.left)}` },
    { label: t("Interest still to come"), from: `₹${formatRupees(before.interest_left)}`, to: `₹${formatRupees(after.interest_left)}` },
  ];
  if (before.net_pay !== null && after.net_pay !== null) {
    rows.push({ label: t("Net pay on this payroll"), from: `₹${formatRupees(before.net_pay)}`, to: `₹${formatRupees(after.net_pay)}` });
  }
  return (
    <section className="ln-block" aria-live="polite">
      <div className="ln-compare">
        <div className="ln-compare-head"><span>{t("What changes")}</span><span>{t("Now")}</span><span>{t("After")}</span></div>
        {rows.map(row => (
          <div key={row.label} className={row.from === row.to ? undefined : "is-changed"}><span>{row.label}</span><span>{row.from}</span><b>{row.to}</b></div>
        ))}
      </div>
      <div className="ln-note ln-block">
        <b>{changeInMonths(t, after.months_left - before.months_left)}.</b>{" "}
        {isLastDifferent && after.last_amount && t("The last month takes what is left, ₹{amount}, so the total is exact to the paisa.", { amount: formatRupees(after.last_amount) })}
      </div>
      <details className="ln-plan" open={plan.length <= 12}>
        <summary>{t("New monthly plan ({count})", { count: plan.length })}</summary>
        <div className="ln-scroll" style={{ maxHeight: 240, overflowY: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("Due")}</th>
                <th className="ln-num">{t("Deduction (₹)")}</th>
                <th className="ln-num">{t("Interest (₹)")}</th>
                <th className="ln-num">{t("Left after it (₹)")}</th>
              </tr>
            </thead>
            <tbody>
              {plan.map(row => (
                <tr key={row.due_date}>
                  <td style={{ whiteSpace: "nowrap" }}>{formatDate(row.due_date)}</td>
                  <td className="ln-num">{row.amount === usual ? formatRupees(row.amount) : <b>{formatRupees(row.amount)}</b>}</td>
                  <td className="ln-num">{formatRupees(row.interest)}</td>
                  <td className="ln-num">{formatRupees(row.left_after)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}

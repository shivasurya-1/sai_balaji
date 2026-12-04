"use client";

// Month by month: what was paid, what the new CTC would have paid, and the difference (arrears, or a recovery when negative),
// with the payroll month the total goes into. Used before deciding (preview) and after the change is applied.

import { useT } from "@/hooks/useI18n";
import type { ArrearsPreview } from "@/types/reviewCase";

interface ArrearsTableProps {
  preview: ArrearsPreview;
  /** True once the amount has been added to payroll; false for a preview. */
  isBooked?: boolean;
}

/** Payroll amounts keep paise (the adjustment is booked to the paisa); a negative one reads "-₹1,234.50". */
function rupees(value: string | number): string {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "—";
  const text = Math.abs(amount).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${amount < 0 ? "-" : ""}₹${text}`;
}

function monthName(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { month: "long", year: "numeric" });
}

export default function ArrearsTable({ preview, isBooked = false }: ArrearsTableProps) {
  const t = useT();
  const total = Number(preview.total);
  if (preview.months.length === 0) {
    return <p className="rv-muted" style={{ margin: 0 }}>{t("No month has been paid from this date yet, so there are no arrears: payroll pays the new amount from the next run.")}</p>;
  }
  const word = total >= 0 ? t("Arrears") : t("Recovery");
  return (
    <div>
      <div style={{ overflowX: "auto" }}>
        <table className="rv-table" style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
          <thead>
            <tr style={{ textAlign: "left", color: "var(--muted)" }}>
              <th scope="col" style={{ padding: "6px 8px" }}>{t("Month")}</th>
              <th scope="col" style={{ padding: "6px 8px", textAlign: "right" }}>{t("Paid")}</th>
              <th scope="col" style={{ padding: "6px 8px", textAlign: "right" }}>{t("At the new pay")}</th>
              <th scope="col" style={{ padding: "6px 8px", textAlign: "right" }}>{t("Difference")}</th>
            </tr>
          </thead>
          <tbody>
            {preview.months.map(row => (
              <tr key={row.month} style={{ borderTop: "1px solid var(--line-soft)" }}>
                <td style={{ padding: "6px 8px" }}>
                  {monthName(row.month)}
                  {Number(row.share_of_month) < 1 && <span className="rv-muted"> · {t("part month")}</span>}
                </td>
                <td style={{ padding: "6px 8px", textAlign: "right" }}>{rupees(row.paid_earned)}</td>
                <td style={{ padding: "6px 8px", textAlign: "right" }}>{rupees(row.corrected_earned)}</td>
                <td style={{ padding: "6px 8px", textAlign: "right", fontWeight: 600, color: Number(row.difference) < 0 ? "var(--crit)" : "var(--ok)" }}>
                  {rupees(row.difference)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="rv-summary" style={{ marginTop: 10 }} role="status">
        <i className={`ti ${total >= 0 ? "ti-cash" : "ti-cash-off"}`} aria-hidden="true" />{" "}
        {isBooked
          ? t("{word} of {amount} added to the {month} payroll.", { word, amount: rupees(Math.abs(total)), month: monthName(preview.pay_month) })
          : t("{word} of {amount} will go into the {month} payroll once the change is approved.", { word, amount: rupees(Math.abs(total)), month: monthName(preview.pay_month) })}
      </p>
      {preview.not_computed.length > 0 && (
        <p className="alert alert-info" style={{ marginTop: 8 }}>
          {t("Not worked out automatically (no salary structure on the payslip): {months}. Payroll adds these by hand.", { months: preview.not_computed.map(monthName).join(", ") })}
        </p>
      )}
    </div>
  );
}

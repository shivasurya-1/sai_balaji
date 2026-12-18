"use client";

// After a pay change or promotion is decided: where its approval stands (it is applied only after a second person approves),
// what changes, and once applied, the arrears or recovery added to payroll.

import ArrearsTable from "@/components/reviews/ArrearsTable";
import { useT } from "@/hooks/useI18n";
import type { PayOutcomeView } from "@/types/reviewCase";

const TONE: Record<PayOutcomeView["status"], string> = {
  pending: "warn", applied: "ok", rejected: "crit", cancelled: "crit", failed: "crit", missing: "crit",
};

function amount(value: string | null): string {
  return value ? `₹${Math.round(Number(value)).toLocaleString("en-IN")}` : "—";
}

/** The outcome stores annual CTC; it is shown monthly, as it is entered. */
function monthlyOf(annual: string | null): string | null {
  return annual ? String(Number(annual) / 12) : null;
}

export default function PayOutcomeSummary({ pay }: { pay: PayOutcomeView }) {
  const t = useT();
  const isApplied = pay.status === "applied";
  const arrears = isApplied ? pay.arrears_applied : pay.arrears_preview;
  return (
    <div style={{ marginTop: 12, display: "grid", gap: 10 }}>
      <div className="rv-choice-row" style={{ alignItems: "center" }}>
        <span className={`rv-chip ${TONE[pay.status]}`}>
          <i className={`ti ${isApplied ? "ti-circle-check" : pay.status === "pending" ? "ti-clock" : "ti-alert-triangle"}`} aria-hidden="true" />
          {pay.status === "pending" && pay.waiting_for ? t("Waiting for {who} to approve", { who: t(pay.waiting_for) }) : t(pay.status_label)}
        </span>
        {pay.position_title && <span className="rv-chip"><i className="ti ti-trending-up" aria-hidden="true" />{pay.position_title}</span>}
        {pay.annual_ctc && (
          <span className="rv-chip"><i className="ti ti-currency-rupee" aria-hidden="true" />
            {t("{from} → {to} a month", { from: amount(monthlyOf(pay.previous_ctc)), to: amount(monthlyOf(pay.annual_ctc)) })}
          </span>
        )}
      </div>
      {pay.status === "pending" && (
        <p className="rv-muted" style={{ margin: 0 }}>{t("Nothing changes until it is approved. The approver finds it under Approvals › Personnel actions.")}</p>
      )}
      {arrears && <ArrearsTable preview={arrears} isBooked={isApplied && Boolean(pay.arrears_adjustment_id)} />}
    </div>
  );
}

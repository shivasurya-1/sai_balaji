"use client";

import { useT } from "@/hooks/useI18n";
import { FEATURES } from "@/lib/features";
import { formatRupees } from "@/lib/loanPreview";
import type { LoanSummary } from "@/types/loans";

interface LoanSummaryCardsProps {
  summary: LoanSummary | null;
  loading: boolean;
  onSelectRequests: () => void;
  onSelectLoans: () => void;
}

export default function LoanSummaryCards({
  summary,
  loading,
  onSelectRequests,
  onSelectLoans,
}: LoanSummaryCardsProps) {
  const t = useT();
  const disbursed = Number(summary?.total_disbursed ?? 0);
  const recovered = Number(summary?.total_recovered ?? 0);
  const outstanding = Number(summary?.total_outstanding ?? 0);
  const recoveryPct = disbursed > 0 ? Math.min(100, Math.round((recovered / disbursed) * 100)) : 0;
  const pendingCount = summary?.pending_requests ?? 0;

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
        gap: 14,
        marginBottom: 20,
      }}
    >
      {FEATURES.loanRequests && (
        <button
          type="button"
          onClick={onSelectRequests}
          className="card"
          style={{
            padding: 16,
            textAlign: "left",
            cursor: "pointer",
            border: pendingCount > 0 ? "1.5px solid color-mix(in srgb, var(--warn) 45%, var(--outline-v))" : undefined,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
            <span style={{ fontSize: 12, fontWeight: 600, color: "var(--on-variant)" }}>{t("Pending Requests")}</span>
            <i className="ti ti-clock-hour-4" style={{ fontSize: 18, color: pendingCount > 0 ? "var(--warn)" : "var(--on-variant)" }} />
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: "var(--on-bg)", fontVariantNumeric: "tabular-nums" }}>
            {loading ? "—" : pendingCount}
          </div>
          <div style={{ fontSize: 11.5, color: "var(--on-variant)", marginTop: 4 }}>
            {loading
              ? t("Loading…")
              : t("{approved} approved · {rejected} declined", {
                  approved: summary?.approved_requests ?? 0,
                  rejected: summary?.rejected_requests ?? 0,
                })}
          </div>
        </button>
      )}

      <button type="button" onClick={onSelectLoans} className="card" style={{ padding: 16, textAlign: "left", cursor: "pointer" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
          <span style={{ fontSize: 12, fontWeight: 600, color: "var(--on-variant)" }}>{t("Active Loans")}</span>
          <i className="ti ti-cash" style={{ fontSize: 18, color: "var(--primary)" }} />
        </div>
        <div style={{ fontSize: 24, fontWeight: 800, color: "var(--on-bg)", fontVariantNumeric: "tabular-nums" }}>
          {loading ? "—" : summary?.active_loans ?? 0}
        </div>
        <div style={{ fontSize: 11.5, color: "var(--on-variant)", marginTop: 4 }}>
          {loading
            ? t("Loading…")
            : summary && summary.reserved_emis_count > 0
              ? t("{count} EMIs queued in open payroll", { count: summary.reserved_emis_count })
              : t("{closed} repaid · {foreclosed} closed early", {
                  closed: summary?.closed_loans ?? 0,
                  foreclosed: summary?.foreclosed_loans ?? 0,
                })}
        </div>
      </button>

      <div className="card" style={{ padding: 16 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
          <span style={{ fontSize: 12, fontWeight: 600, color: "var(--on-variant)" }}>{t("Total Disbursed")}</span>
          <i className="ti ti-currency-rupee" style={{ fontSize: 18, color: "var(--info)" }} />
        </div>
        <div style={{ fontSize: 22, fontWeight: 800, color: "var(--on-bg)", fontVariantNumeric: "tabular-nums" }}>
          {loading ? "—" : `₹${formatRupees(disbursed)}`}
        </div>
        <div style={{ fontSize: 11.5, color: "var(--on-variant)", marginTop: 4 }}>
          {loading ? t("Loading…") : t("Recovered: ₹{amount}", { amount: formatRupees(recovered) })}
        </div>
      </div>

      <div className="card" style={{ padding: 16 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
          <span style={{ fontSize: 12, fontWeight: 600, color: "var(--on-variant)" }}>{t("Outstanding Balance")}</span>
          <i className="ti ti-chart-pie" style={{ fontSize: 18, color: "var(--success)" }} />
        </div>
        <div style={{ fontSize: 22, fontWeight: 800, color: "var(--on-bg)", fontVariantNumeric: "tabular-nums" }}>
          {loading ? "—" : `₹${formatRupees(outstanding)}`}
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 6 }}>
          <div style={{ flex: 1, height: 6, borderRadius: 999, background: "var(--bg-low)", overflow: "hidden" }}>
            <div style={{ width: `${recoveryPct}%`, height: "100%", background: "var(--success)", borderRadius: 999 }} />
          </div>
          <span style={{ fontSize: 11.5, fontWeight: 700, color: "var(--success)", fontVariantNumeric: "tabular-nums" }}>
            {recoveryPct}%
          </span>
        </div>
      </div>
    </div>
  );
}

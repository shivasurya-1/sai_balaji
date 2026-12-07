"use client";

import { useState } from "react";
import { useFetch } from "@/hooks/useFetch";
import { useT } from "@/hooks/useI18n";
import { API } from "@/lib/api/endpoints";
import type { EcrValidationReport } from "@/types/payroll";

interface Props {
  cycleId: string | null;
}

const fmt = (n: number) => `₹${n.toLocaleString("en-IN")}`;

export default function EcrPreflightCard({ cycleId }: Props) {
  const t = useT();
  const [showChallan, setShowChallan] = useState(false);
  const [showIssues, setShowIssues] = useState(false);
  const { data, loading } = useFetch<EcrValidationReport>(cycleId ? API.payroll.cycleEcrValidate(cycleId) : null);

  if (!cycleId) return null;
  if (loading) {
    return (
      <div style={{ fontSize: 12, color: "var(--on-variant)", marginTop: 12 }}>
        <i className="ti ti-loader-2 animate-spin" style={{ marginRight: 6 }} />
        {t("Checking UAN readiness and EPFO challan totals…")}
      </div>
    );
  }
  if (!data) return null;

  const { challan_summary: ch, blocking_issues: blocking, warnings } = data;
  const issueCount = blocking.length + warnings.length;

  return (
    <div style={{ marginTop: 14, paddingTop: 12, borderTop: "1px solid var(--outline-v)" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <span
          className={`badge ${data.ready_to_file ? "badge-success" : "badge-warn"}`}
          style={{ display: "inline-flex", alignItems: "center", gap: 6 }}
        >
          <i className={`ti ${data.ready_to_file ? "ti-circle-check" : "ti-alert-triangle"}`} />
          {data.ready_to_file
            ? t("{ready} / {total} employees ready for EPFO upload", { ready: data.ready_count, total: data.employee_count })
            : t("{count} UAN issue(s) to fix before EPFO upload", { count: blocking.length })}
        </span>

        <div style={{ display: "flex", gap: 8 }}>
          {issueCount > 0 && (
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setShowIssues(v => !v)}>
              <i className={`ti ${showIssues ? "ti-chevron-up" : "ti-chevron-down"}`} />
              {t("Details ({count})", { count: issueCount })}
            </button>
          )}
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setShowChallan(v => !v)}>
            <i className={`ti ${showChallan ? "ti-chevron-up" : "ti-receipt"}`} />
            {t("Challan Summary")} ({fmt(ch.grand_total)})
          </button>
        </div>
      </div>

      {showIssues && issueCount > 0 && (
        <div style={{ marginTop: 10, padding: "10px 12px", borderRadius: "var(--radius)", background: "var(--bg-low)", fontSize: 12 }}>
          {blocking.map((item, idx) => (
            <div key={`b-${idx}`} style={{ color: "var(--error)", marginBottom: 4 }}>
              <strong>{item.employee_name}</strong> ({item.employee_code || "—"}): {item.issue}
            </div>
          ))}
          {warnings.map((item, idx) => (
            <div key={`w-${idx}`} style={{ color: "var(--on-variant)", marginBottom: 4 }}>
              <strong>{item.employee_name}</strong> ({item.employee_code || "—"}): {item.issue}
            </div>
          ))}
        </div>
      )}

      {showChallan && (
        <div style={{ marginTop: 10, padding: "10px 12px", borderRadius: "var(--radius)", background: "var(--bg-low)", fontSize: 12 }}>
          <div style={{ display: "grid", gridTemplateColumns: "1fr auto", gap: "4px 16px" }}>
            <span style={{ color: "var(--on-variant)" }}>{t("A/c 1 — Employee EPF + Employer Diff")}</span>
            <strong style={{ textAlign: "right" }}>{fmt(ch.account_1_total)}</strong>
            <span style={{ color: "var(--on-variant)" }}>{t("A/c 2 — EPF Admin Charges")}</span>
            <strong style={{ textAlign: "right" }}>{fmt(ch.account_2_admin)}</strong>
            <span style={{ color: "var(--on-variant)" }}>{t("A/c 10 — Employer EPS Contribution")}</span>
            <strong style={{ textAlign: "right" }}>{fmt(ch.account_10_eps)}</strong>
            <span style={{ color: "var(--on-variant)" }}>{t("A/c 21 — EDLI Contribution")}</span>
            <strong style={{ textAlign: "right" }}>{fmt(ch.account_21_edli)}</strong>
            <span style={{ color: "var(--on-variant)" }}>{t("A/c 22 — EDLI Admin Charges")}</span>
            <strong style={{ textAlign: "right" }}>{fmt(ch.account_22_edli_admin)}</strong>
            <span style={{ fontWeight: 700, paddingTop: 6, borderTop: "1px solid var(--outline-v)" }}>{t("Total Payable to EPFO")}</span>
            <strong style={{ textAlign: "right", paddingTop: 6, borderTop: "1px solid var(--outline-v)", color: "var(--primary)" }}>{fmt(ch.grand_total)}</strong>
          </div>
        </div>
      )}
    </div>
  );
}

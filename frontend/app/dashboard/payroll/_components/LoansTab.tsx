"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { useLoans, useLoanSummary } from "@/hooks/useLoans";
import { formatRupees } from "@/lib/loanPreview";
import type { LoanStatus } from "@/types/loans";
import LoanActivityLogPanel from "./LoanActivityLogPanel";
import LoanFormModal from "./LoanFormModal";
import LoanRequestsPanel from "./LoanRequestsPanel";
import LoanScheduleModal from "./LoanScheduleModal";
import LoanSummaryCards from "./LoanSummaryCards";
import LoanTypesPanel from "./LoanTypesPanel";
import { LoanWorkflowGuide } from "./LoanWorkflowSteps";

type SubTab = "loans" | "requests" | "types" | "logs";

const STATUS: Record<LoanStatus, { label: string; badge: string }> = {
  active: { label: "Active", badge: "badge-success" },
  closed: { label: "Repaid", badge: "badge-neutral" },
  foreclosed: { label: "Closed early", badge: "badge-warning" },
};

/** HR / Admin Loans & Advances workspace: KPIs, 5-step workflow, requests, active/past loans, loan types, and audit logs. */
export default function LoansTab() {
  const t = useT();
  const canEdit = usePermission("payroll.edit");
  const [subTab, setSubTab] = useState<SubTab>("loans");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("active");
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(false);
  const [openLoanId, setOpenLoanId] = useState<string | null>(null);

  const summary = useLoanSummary();
  const { data, loading, refetch } = useLoans({ search, status, page });
  const rows = data?.results ?? [];

  function refreshAll() {
    refetch();
    summary.refetch();
  }

  const pendingRequests = summary.data?.pending_requests ?? 0;

  return (
    <div style={{ marginTop: 20 }}>
      <LoanSummaryCards
        summary={summary.data}
        loading={summary.loading}
        onSelectRequests={() => setSubTab("requests")}
        onSelectLoans={() => setSubTab("loans")}
      />

      <LoanWorkflowGuide />

      {/* Sub-navigation bar */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
          borderBottom: "1px solid var(--outline-v)",
          marginBottom: 18,
        }}
      >
        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
          <button type="button" className={`tab${subTab === "loans" ? " active" : ""}`} onClick={() => setSubTab("loans")}>
            <i className="ti ti-cash" style={{ marginRight: 5 }} />
            {t("Active & Past Loans")}
          </button>
          <button type="button" className={`tab${subTab === "requests" ? " active" : ""}`} onClick={() => setSubTab("requests")}>
            <i className="ti ti-inbox" style={{ marginRight: 5 }} />
            {t("Requests")}
            {pendingRequests > 0 && (
              <span className="badge badge-warning" style={{ marginLeft: 6 }}>{pendingRequests}</span>
            )}
          </button>
          <button type="button" className={`tab${subTab === "types" ? " active" : ""}`} onClick={() => setSubTab("types")}>
            <i className="ti ti-tags" style={{ marginRight: 5 }} />
            {t("Loan Types")}
          </button>
          <button type="button" className={`tab${subTab === "logs" ? " active" : ""}`} onClick={() => setSubTab("logs")}>
            <i className="ti ti-history" style={{ marginRight: 5 }} />
            {t("Activity Log")}
          </button>
        </div>

        {canEdit && (
          <button type="button" className="btn btn-filled btn-sm" style={{ marginBottom: 6 }} onClick={() => setAdding(true)}>
            <i className="ti ti-plus" /> {t("Record loan or advance")}
          </button>
        )}
      </div>

      {subTab === "loans" && (
        <div>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", marginBottom: 16 }}>
            <input
              className="field-input"
              style={{ width: 240 }}
              placeholder={t("Search by name or code")}
              value={search}
              onChange={e => { setSearch(e.target.value); setPage(1); }}
            />
            <select
              className="field-input field-select"
              style={{ width: 165 }}
              value={status}
              onChange={e => { setStatus(e.target.value); setPage(1); }}
            >
              <option value="active">{t("Active")}</option>
              <option value="closed">{t("Repaid")}</option>
              <option value="foreclosed">{t("Closed early")}</option>
              <option value="">{t("All statuses")}</option>
            </select>
          </div>

          {loading ? (
            <div style={{ padding: 32, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading loans…")}</div>
          ) : rows.length === 0 ? (
            <div style={{ padding: 40, textAlign: "center", color: "var(--on-variant)", border: "1.5px dashed var(--outline-v)", borderRadius: "var(--radius)" }}>
              <i className="ti ti-cash" style={{ fontSize: 32, display: "block", marginBottom: 8 }} />
              {t("No loans or advances found.")}
            </div>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>{t("Employee")}</th>
                    <th>{t("Type")}</th>
                    <th>{t("Disbursed")}</th>
                    <th style={{ textAlign: "right" }}>{t("Principal (₹)")}</th>
                    <th style={{ textAlign: "right" }}>{t("EMI / Tenure")}</th>
                    <th style={{ minWidth: 160 }}>{t("Recovery Progress")}</th>
                    <th>{t("Status")}</th>
                    <th style={{ textAlign: "right" }}>{t("Details")}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map(loan => {
                    const principal = Number(loan.principal_amount);
                    const recovered = Number(loan.recovered_amount);
                    const pct = principal > 0 ? Math.min(100, Math.round((recovered / principal) * 100)) : 0;
                    return (
                      <tr key={loan.id} style={{ cursor: "pointer" }} onClick={() => setOpenLoanId(loan.id)}>
                        <td>
                          <div style={{ fontWeight: 600 }}>{loan.employee_name}</div>
                          <span style={{ fontFamily: "monospace", fontSize: 11.5, color: "var(--on-variant)" }}>{loan.employee_code}</span>
                        </td>
                        <td>
                          <div>{loan.loan_type_name}</div>
                          {loan.interest_type && loan.interest_type !== "none" && (
                            <span style={{ fontSize: 11.5, color: "var(--on-variant)" }}>
                              {loan.interest_rate}% {loan.interest_type}
                            </span>
                          )}
                        </td>
                        <td style={{ whiteSpace: "nowrap" }}>{loan.disbursement_date}</td>
                        <td style={{ textAlign: "right", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                          ₹{formatRupees(loan.principal_amount)}
                        </td>
                        <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums", fontSize: 12.5 }}>
                          {loan.monthly_installment ? `₹${formatRupees(loan.monthly_installment)}/mo` : t("{n} months", { n: loan.tenure_months })}
                        </td>
                        <td>
                          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11.5, marginBottom: 4 }}>
                            <span style={{ color: "var(--on-variant)" }}>{t("Left")}: ₹{formatRupees(loan.outstanding_balance)}</span>
                            <span style={{ fontWeight: 700, color: "var(--success)" }}>{pct}%</span>
                          </div>
                          <div style={{ height: 6, borderRadius: 999, background: "var(--bg-low)", overflow: "hidden" }}>
                            <div style={{ width: `${pct}%`, height: "100%", background: "var(--success)", borderRadius: 999 }} />
                          </div>
                        </td>
                        <td>
                          <span className={`badge ${STATUS[loan.status].badge}`}>{t(STATUS[loan.status].label)}</span>
                        </td>
                        <td style={{ textAlign: "right" }}>
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={e => { e.stopPropagation(); setOpenLoanId(loan.id); }}
                          >
                            {t("Schedule & Logs")}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>

              {data && data.total_pages > 1 && (
                <div style={{ display: "flex", justifyContent: "center", gap: 8, marginTop: 14 }}>
                  <button type="button" className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>
                    <i className="ti ti-chevron-left" /> {t("Previous")}
                  </button>
                  <span style={{ fontSize: 12, alignSelf: "center" }}>
                    {t("Page {page} of {total}", { page: data.page, total: data.total_pages })}
                  </span>
                  <button type="button" className="btn btn-ghost btn-sm" disabled={page >= data.total_pages} onClick={() => setPage(p => p + 1)}>
                    {t("Next")} <i className="ti ti-chevron-right" />
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {subTab === "requests" && (
        <LoanRequestsPanel
          canEdit={canEdit}
          onDecided={refreshAll}
          onOpenLoan={loanId => setOpenLoanId(loanId)}
        />
      )}

      {subTab === "types" && <LoanTypesPanel canEdit={canEdit} onChanged={refreshAll} />}

      {subTab === "logs" && <LoanActivityLogPanel />}

      {adding && (
        <LoanFormModal
          onClose={() => setAdding(false)}
          onSaved={() => { setAdding(false); refreshAll(); }}
        />
      )}
      {openLoanId && (
        <LoanScheduleModal
          loanId={openLoanId}
          canEdit={canEdit}
          onClose={() => setOpenLoanId(null)}
          onChanged={refreshAll}
        />
      )}
    </div>
  );
}

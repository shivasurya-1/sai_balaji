"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { useLoanRequests, useLoanTypes } from "@/hooks/useLoans";
import { formatRupees } from "@/lib/loanPreview";
import type { LoanRequestRow, LoanRequestStatus } from "@/types/loans";
import LoanRequestDecisionModal from "./LoanRequestDecisionModal";

interface LoanRequestsPanelProps {
  canEdit: boolean;
  onDecided: () => void;
  onOpenLoan: (loanId: string) => void;
}

const REQUEST_STATUS: Record<LoanRequestStatus, { label: string; badge: string }> = {
  pending: { label: "Waiting", badge: "badge-warning" },
  approved: { label: "Approved", badge: "badge-success" },
  rejected: { label: "Declined", badge: "badge-error" },
  cancelled: { label: "Cancelled", badge: "badge-neutral" },
};

/** Full employee loan/advance request queue & decision history. */
export default function LoanRequestsPanel({ canEdit, onDecided, onOpenLoan }: LoanRequestsPanelProps) {
  const t = useT();
  const [status, setStatus] = useState("pending");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const { data, loading, error, refetch } = useLoanRequests(status, search, page);
  const { types: loanTypes } = useLoanTypes(false);
  const [activeDecision, setActiveDecision] = useState<{ row: LoanRequestRow; kind: "approve" | "reject" } | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const rows = data?.results ?? [];

  function handleDecisionSuccess(message: string) {
    setActiveDecision(null);
    setFeedback(message);
    refetch();
    onDecided();
  }

  return (
    <div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", marginBottom: 16 }}>
        <input
          className="field-input"
          style={{ width: 240 }}
          placeholder={t("Search employee or reason")}
          value={search}
          onChange={e => { setSearch(e.target.value); setPage(1); }}
        />
        <select
          className="field-input field-select"
          style={{ width: 165 }}
          value={status}
          onChange={e => { setStatus(e.target.value); setPage(1); }}
        >
          <option value="pending">{t("Waiting")}</option>
          <option value="approved">{t("Approved")}</option>
          <option value="rejected">{t("Declined")}</option>
          <option value="cancelled">{t("Cancelled")}</option>
          <option value="">{t("All statuses")}</option>
        </select>
      </div>

      {feedback && (
        <div className="alert alert-success mb-16">
          <i className="ti ti-circle-check" />
          <div>{feedback}</div>
        </div>
      )}
      {error && <div className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{error}</div></div>}

      {loading ? (
        <div style={{ padding: 32, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading requests…")}</div>
      ) : rows.length === 0 ? (
        <div style={{ padding: 40, textAlign: "center", color: "var(--on-variant)", border: "1.5px dashed var(--outline-v)", borderRadius: "var(--radius)" }}>
          <i className="ti ti-inbox" style={{ fontSize: 32, display: "block", marginBottom: 8 }} />
          {t("No loan or advance requests found.")}
        </div>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("Employee")}</th>
                <th style={{ textAlign: "right" }}>{t("Amount (₹)")}</th>
                <th style={{ textAlign: "right" }}>{t("Repayment (₹/mo)")}</th>
                <th>{t("Reason & Decision")}</th>
                <th>{t("Requested On")}</th>
                <th>{t("Status")}</th>
                <th style={{ textAlign: "right" }}>{t("Actions")}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(row => (
                <tr key={row.id}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{row.employee_name}</div>
                    <span style={{ fontFamily: "monospace", fontSize: 11.5, color: "var(--on-variant)" }}>{row.employee_code}</span>
                  </td>
                  <td style={{ textAlign: "right", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                    ₹{formatRupees(row.amount)}
                  </td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                    {row.status === "approved" && row.monthly_installment
                      ? <span style={{ fontWeight: 600 }}>₹{formatRupees(row.monthly_installment)}</span>
                      : row.requested_installment
                        ? <span style={{ color: "var(--on-variant)" }}>~₹{formatRupees(row.requested_installment)}</span>
                        : "—"}
                  </td>
                  <td style={{ maxWidth: 280 }}>
                    <div style={{ fontSize: 13 }}>{row.reason}</div>
                    {row.decided_by_name && (
                      <div style={{ fontSize: 11.5, color: "var(--on-variant)", marginTop: 2 }}>
                        {t("By {name}", { name: row.decided_by_name })}
                        {row.decided_at ? ` · ${row.decided_at.slice(0, 10)}` : ""}
                        {row.decision_note ? ` — ${row.decision_note}` : ""}
                      </div>
                    )}
                  </td>
                  <td style={{ fontSize: 12.5, whiteSpace: "nowrap" }}>{row.created_at.slice(0, 10)}</td>
                  <td>
                    <span className={`badge ${REQUEST_STATUS[row.status].badge}`}>
                      {t(REQUEST_STATUS[row.status].label)}
                    </span>
                  </td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    {row.status === "pending" && canEdit && (
                      <>
                        <button type="button" className="btn btn-filled btn-sm" onClick={() => setActiveDecision({ row, kind: "approve" })}>
                          {t("Approve")}
                        </button>{" "}
                        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setActiveDecision({ row, kind: "reject" })}>
                          {t("Decline")}
                        </button>
                      </>
                    )}
                    {row.loan && (() => {
                      const createdLoanId = row.loan;
                      return (
                        <button type="button" className="btn btn-ghost btn-sm" onClick={() => onOpenLoan(createdLoanId)}>
                          <i className="ti ti-calendar-stats" /> {t("View Loan")}
                        </button>
                      );
                    })()}
                  </td>
                </tr>
              ))}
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

      {activeDecision && (
        <LoanRequestDecisionModal
          row={activeDecision.row}
          kind={activeDecision.kind}
          loanTypes={loanTypes}
          onClose={() => setActiveDecision(null)}
          onSuccess={handleDecisionSuccess}
        />
      )}
    </div>
  );
}

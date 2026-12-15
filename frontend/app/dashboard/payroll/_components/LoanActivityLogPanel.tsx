"use client";

import { Fragment, useState } from "react";
import { useT } from "@/hooks/useI18n";
import { useLoanLogs } from "@/hooks/useLoans";
import { formatDate } from "@/lib/formatDate";
import type { LoanAuditEntry } from "@/types/loans";

const ACTION_BADGE: Record<string, { badge: string; icon: string }> = {
  loan_requested: { badge: "badge-info", icon: "ti-file-plus" },
  loan_request_approved: { badge: "badge-success", icon: "ti-check" },
  loan_request_rejected: { badge: "badge-error", icon: "ti-x" },
  loan_request_cancelled: { badge: "badge-neutral", icon: "ti-ban" },
  loan_created: { badge: "badge-success", icon: "ti-cash" },
  loan_emi_postponed: { badge: "badge-warning", icon: "ti-calendar-forward" },
  loan_foreclosed: { badge: "badge-warning", icon: "ti-lock-check" },
  loan_instalment_changed: { badge: "badge-warning", icon: "ti-adjustments" },
  loan_payment_recorded: { badge: "badge-success", icon: "ti-cash-banknote" },
  loan_payment_voided: { badge: "badge-error", icon: "ti-receipt-off" },
  loan_closed: { badge: "badge-success", icon: "ti-circle-check" },
  loan_type_created: { badge: "badge-info", icon: "ti-tag" },
  loan_type_updated: { badge: "badge-info", icon: "ti-edit" },
};

const ACTION_FILTER_OPTIONS = [
  { value: "", label: "All actions" },
  { value: "loan_requested", label: "Loan request submitted" },
  { value: "loan_request_approved", label: "Loan request approved" },
  { value: "loan_request_rejected", label: "Loan request declined" },
  { value: "loan_request_cancelled", label: "Loan request cancelled" },
  { value: "loan_created", label: "Loan recorded" },
  { value: "loan_emi_postponed", label: "EMI postponed" },
  { value: "loan_foreclosed", label: "Loan foreclosed" },
  { value: "loan_instalment_changed", label: "Monthly amount changed" },
  { value: "loan_payment_recorded", label: "Repayment received" },
  { value: "loan_payment_voided", label: "Repayment cancelled" },
  { value: "loan_closed", label: "Loan settled and closed" },
  { value: "loan_type_created", label: "Loan type created" },
  { value: "loan_type_updated", label: "Loan type updated" },
] as const;

function formatTimestamp(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${formatDate(date)} · ${date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: true })}`;
}

/** Compact vertical audit timeline used inside a single loan's detail modal. */
export function LoanDetailLogTimeline({ entries, loading }: { entries: LoanAuditEntry[]; loading: boolean }) {
  const t = useT();
  if (loading) {
    return <div style={{ padding: 24, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading activity log…")}</div>;
  }
  if (entries.length === 0) {
    return (
      <div style={{ padding: 28, textAlign: "center", color: "var(--on-variant)", border: "1.5px dashed var(--outline-v)", borderRadius: "var(--radius)" }}>
        <i className="ti ti-history-off" style={{ fontSize: 28, display: "block", marginBottom: 6 }} />
        {t("No activity recorded for this loan yet.")}
      </div>
    );
  }
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {entries.map(entry => {
        const meta = ACTION_BADGE[entry.action] ?? { badge: "badge-neutral", icon: "ti-history" };
        return (
          <div
            key={entry.id}
            style={{
              display: "flex",
              gap: 12,
              padding: 12,
              borderRadius: 10,
              border: "1px solid var(--outline-v)",
              background: "var(--surface)",
            }}
          >
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 4 }}>
                <span className={`badge ${meta.badge}`}>
                  <i className={`ti ${meta.icon}`} style={{ marginRight: 4 }} />
                  {t(entry.action_label)}
                </span>
                <span style={{ fontSize: 12, color: "var(--on-variant)" }}>{formatTimestamp(entry.created_at)}</span>
              </div>
              <div style={{ fontSize: 13, fontWeight: 600, color: "var(--on-bg)" }}>{entry.summary}</div>
              <div style={{ fontSize: 12, color: "var(--on-variant)", marginTop: 3 }}>
                {t("By {actor}", { actor: entry.actor_name })}
                {entry.actor_email ? ` (${entry.actor_email})` : ""}
                {entry.ip_address ? ` · IP ${entry.ip_address}` : ""}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

/** Full filterable & paginated Activity Log panel for the Loans & Advances workspace. */
export default function LoanActivityLogPanel() {
  const t = useT();
  const [action, setAction] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const { data, loading, error, refetch } = useLoanLogs({ action, search, page });
  const rows = data?.results ?? [];

  return (
    <div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", marginBottom: 16 }}>
        <input
          className="field-input"
          style={{ width: 240 }}
          placeholder={t("Search actor, email, branch or ID")}
          value={search}
          onChange={e => { setSearch(e.target.value); setPage(1); }}
        />
        <select
          className="field-input field-select"
          style={{ width: 220 }}
          value={action}
          onChange={e => { setAction(e.target.value); setPage(1); }}
        >
          {ACTION_FILTER_OPTIONS.map(option => (
            <option key={option.value} value={option.value}>{t(option.label)}</option>
          ))}
        </select>
        <button type="button" className="btn btn-ghost btn-sm" onClick={refetch} style={{ marginLeft: "auto" }}>
          <i className="ti ti-refresh" /> {t("Refresh")}
        </button>
      </div>

      {error && <div className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{error}</div></div>}

      {loading ? (
        <div style={{ padding: 32, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading activity log…")}</div>
      ) : rows.length === 0 ? (
        <div style={{ padding: 40, textAlign: "center", color: "var(--on-variant)", border: "1.5px dashed var(--outline-v)", borderRadius: "var(--radius)" }}>
          <i className="ti ti-history-off" style={{ fontSize: 32, display: "block", marginBottom: 8 }} />
          {t("No loan or advance activity logs found.")}
        </div>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("When")}</th>
                <th>{t("Action")}</th>
                <th>{t("Details")}</th>
                <th>{t("Actor")}</th>
                <th>{t("Branch")}</th>
                <th style={{ width: 40 }} />
              </tr>
            </thead>
            <tbody>
              {rows.map(entry => {
                const meta = ACTION_BADGE[entry.action] ?? { badge: "badge-neutral", icon: "ti-history" };
                const isOpen = expandedId === entry.id;
                return (
                  <Fragment key={entry.id}>
                    <tr style={{ cursor: "pointer" }} onClick={() => setExpandedId(isOpen ? null : entry.id)}>
                      <td style={{ whiteSpace: "nowrap", fontSize: 12.5 }}>{formatTimestamp(entry.created_at)}</td>
                      <td>
                        <span className={`badge ${meta.badge}`}>
                          <i className={`ti ${meta.icon}`} style={{ marginRight: 4 }} />
                          {t(entry.action_label)}
                        </span>
                      </td>
                      <td style={{ fontSize: 13 }}>{entry.summary}</td>
                      <td>
                        <div style={{ fontWeight: 600, fontSize: 13 }}>{entry.actor_name}</div>
                        {entry.actor_email && <div style={{ fontSize: 11.5, color: "var(--on-variant)" }}>{entry.actor_email}</div>}
                      </td>
                      <td style={{ fontSize: 12.5, color: "var(--on-variant)" }}>{entry.branch || "—"}</td>
                      <td>
                        <i className={`ti ${isOpen ? "ti-chevron-up" : "ti-chevron-down"}`} style={{ color: "var(--on-variant)" }} />
                      </td>
                    </tr>
                    {isOpen && (
                      <tr>
                        <td colSpan={6} style={{ background: "var(--bg-low)", padding: "12px 16px" }}>
                          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 12, fontSize: 12.5 }}>
                            <div>
                              <div style={{ fontSize: 11, fontWeight: 700, color: "var(--on-variant)", textTransform: "uppercase" }}>{t("Record ID")}</div>
                              <code style={{ fontSize: 12 }}>{entry.object_id || "—"}</code>
                            </div>
                            <div>
                              <div style={{ fontSize: 11, fontWeight: 700, color: "var(--on-variant)", textTransform: "uppercase" }}>{t("IP Address")}</div>
                              <code style={{ fontSize: 12 }}>{entry.ip_address || "—"}</code>
                            </div>
                            <div>
                              <div style={{ fontSize: 11, fontWeight: 700, color: "var(--on-variant)", textTransform: "uppercase" }}>{t("Recorded Changes")}</div>
                              <code style={{ fontSize: 11.5, wordBreak: "break-word" }}>
                                {Object.keys(entry.changes).length > 0 ? JSON.stringify(entry.changes) : "—"}
                              </code>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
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
  );
}

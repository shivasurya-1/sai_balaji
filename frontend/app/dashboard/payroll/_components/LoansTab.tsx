"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import Pagination from "@/components/shared/Pagination";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { exportLoans, loanErrorMessage, useLoans, useLoanSummary } from "@/hooks/useLoans";
import { FEATURES } from "@/lib/features";
import LoanActivityLogPanel from "./LoanActivityLogPanel";
import LoanRequestsPanel from "./LoanRequestsPanel";
import LoanSummaryCards from "./LoanSummaryCards";
import LoansTable from "./LoansTable";
import LoanTypesPanel from "./LoanTypesPanel";
import { LoanWorkflowGuide } from "./LoanWorkflowSteps";

type SubTab = "loans" | "requests" | "types" | "logs";

/** HR / Admin Loans & Advances workspace: KPIs, 5-step workflow, requests, active/past loans, loan types, and audit logs. */
export default function LoansTab() {
  const t = useT();
  const canEdit = usePermission("payroll.edit");
  const [subTab, setSubTab] = useState<SubTab>("loans");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("active");
  const [page, setPage] = useState(1);
  const router = useRouter();
  const canExport = usePermission("payroll.export");
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState("");
  const openLoan = (loanId: string) => router.push(`/dashboard/loans/${loanId}`);

  const summary = useLoanSummary();
  const { data, loading, refetch } = useLoans({ search, status, page });
  const rows = data?.results ?? [];

  function refreshAll() {
    refetch();
    summary.refetch();
  }

  async function exportAll() {
    setExporting(true);
    setExportError("");
    try {
      await exportLoans({ search, status });
    } catch (err: unknown) {
      setExportError(loanErrorMessage(err, t("The export could not be prepared. Try again.")));
    } finally {
      setExporting(false);
    }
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
          {FEATURES.loanRequests && (
            <button type="button" className={`tab${subTab === "requests" ? " active" : ""}`} onClick={() => setSubTab("requests")}>
              <i className="ti ti-inbox" style={{ marginRight: 5 }} />
              {t("Requests")}
              {pendingRequests > 0 && (
                <span className="badge badge-warning" style={{ marginLeft: 6 }}>{pendingRequests}</span>
              )}
            </button>
          )}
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
          <Link href="/dashboard/loans/new" className="btn btn-filled btn-sm" style={{ marginBottom: 6 }}>
            <i className="ti ti-plus" aria-hidden="true" /> {t("New loan or advance")}
          </Link>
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
            {canExport && rows.length > 0 && (
              <button type="button" className="btn btn-ghost btn-sm" style={{ marginLeft: "auto" }} onClick={exportAll} disabled={exporting}>
                <i className="ti ti-file-spreadsheet" aria-hidden="true" /> {exporting ? t("Preparing…") : t("Export with transactions")}
              </button>
            )}
          </div>
          {exportError && <div className="alert alert-error mb-16" role="alert">{exportError}</div>}

          {loading ? (
            <div style={{ padding: 32, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading loans…")}</div>
          ) : rows.length === 0 ? (
            <div style={{ padding: 40, textAlign: "center", color: "var(--on-variant)", border: "1.5px dashed var(--outline-v)", borderRadius: "var(--radius)" }}>
              <i className="ti ti-cash" style={{ fontSize: 32, display: "block", marginBottom: 8 }} />
              {t("No loans or advances found.")}
            </div>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <LoansTable rows={rows} onOpen={openLoan} />

              {data && (
                <Pagination page={page} totalPages={data.total_pages} totalCount={data.count} pageSize={20} itemLabel="loans" onPageChange={setPage} />
              )}
            </div>
          )}
        </div>
      )}

      {FEATURES.loanRequests && subTab === "requests" && (
        <LoanRequestsPanel
          canEdit={canEdit}
          onDecided={refreshAll}
          onOpenLoan={openLoan}
        />
      )}

      {subTab === "types" && <LoanTypesPanel canEdit={canEdit} onChanged={refreshAll} />}

      {subTab === "logs" && <LoanActivityLogPanel />}

    </div>
  );
}

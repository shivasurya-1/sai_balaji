"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { useLoans } from "@/hooks/useLoans";
import type { LoanStatus } from "@/types/loans";
import LoanFormModal from "./LoanFormModal";
import LoanRequestsPanel from "./LoanRequestsPanel";
import LoanScheduleModal, { rupees } from "./LoanScheduleModal";

const STATUS: Record<LoanStatus, { label: string; badge: string }> = {
  active: { label: "Active", badge: "badge-success" },
  closed: { label: "Repaid", badge: "badge-neutral" },
  foreclosed: { label: "Closed early", badge: "badge-warning" },
};

/** Loans and salary advances. Payroll deducts each due instalment; the balance goes down when the cycle is marked paid. */
export default function LoansTab() {
  const t = useT();
  const canEdit = usePermission("payroll.edit");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("active");
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(false);
  const [openLoanId, setOpenLoanId] = useState<string | null>(null);
  const { data, loading, refetch } = useLoans({ search, status, page });
  const rows = data?.results ?? [];

  return (
    <div style={{ marginTop: 24 }}>
      <LoanRequestsPanel canEdit={canEdit} onDecided={refetch} />
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center", marginBottom: 20 }}>
        <input className="field-input" style={{ width: 240 }} placeholder={t("Search by name or code")} value={search}
          onChange={e => { setSearch(e.target.value); setPage(1); }} />
        <select className="field-input field-select" style={{ width: 160 }} value={status} onChange={e => { setStatus(e.target.value); setPage(1); }}>
          <option value="active">{t("Active")}</option>
          <option value="closed">{t("Repaid")}</option>
          <option value="foreclosed">{t("Closed early")}</option>
          <option value="">{t("All")}</option>
        </select>
        {canEdit && (
          <button className="btn btn-filled btn-sm" style={{ marginLeft: "auto" }} onClick={() => setAdding(true)}>
            <i className="ti ti-plus" /> {t("Record loan or advance")}
          </button>
        )}
      </div>

      {loading ? (
        <div style={{ padding: 32, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading…")}</div>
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
                <th>{t("Given on")}</th>
                <th style={{ textAlign: "right" }}>{t("Amount (₹)")}</th>
                <th style={{ textAlign: "right" }}>{t("Monthly instalment (₹)")}</th>
                <th style={{ textAlign: "right" }}>{t("Outstanding (₹)")}</th>
                <th>{t("Status")}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(loan => (
                <tr key={loan.id} style={{ cursor: "pointer" }} onClick={() => setOpenLoanId(loan.id)}>
                  <td>{loan.employee_name} <span style={{ fontFamily: "monospace", fontSize: 12, color: "var(--on-variant)" }}>{loan.employee_code}</span></td>
                  <td>{loan.loan_type_name}</td>
                  <td>{loan.disbursement_date}</td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{rupees(loan.principal_amount)}</td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{loan.monthly_installment ? rupees(loan.monthly_installment) : "—"}</td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{rupees(loan.outstanding_balance)}</td>
                  <td><span className={`badge ${STATUS[loan.status].badge}`}>{t(STATUS[loan.status].label)}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
          {data && data.total_pages > 1 && (
            <div style={{ display: "flex", justifyContent: "center", gap: 8, marginTop: 14 }}>
              <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}><i className="ti ti-chevron-left" /> {t("Previous")}</button>
              <span style={{ fontSize: 12, alignSelf: "center" }}>{t("Page {page} of {total}", { page: data.page, total: data.total_pages })}</span>
              <button className="btn btn-ghost btn-sm" disabled={page >= data.total_pages} onClick={() => setPage(p => p + 1)}>{t("Next")} <i className="ti ti-chevron-right" /></button>
            </div>
          )}
        </div>
      )}

      {adding && <LoanFormModal onClose={() => setAdding(false)} onSaved={() => { setAdding(false); refetch(); }} />}
      {openLoanId && <LoanScheduleModal loanId={openLoanId} canEdit={canEdit} onClose={() => setOpenLoanId(null)} onChanged={refetch} />}
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import { useFetch } from "@/hooks/useFetch";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import ConfirmModal from "@/components/ConfirmModal";
import type { EligibleEmployee, EmployeePayslip, ProcessPayrollResult } from "@/types/payroll";
import BackButton from "@/components/shared/BackButton";
import CycleLoanRecoveriesCard from "@/components/loans/CycleLoanRecoveriesCard";
import FlexibleRecoveryCard from "@/components/loans/FlexibleRecoveryCard";
import { payslipFigures } from "@/lib/payslipFigures";
import EarningsBreakdownTable from "./EarningsBreakdownTable";

interface Props {
  cycleId: string;
  onNext: () => void;
  onBack: () => void;
}

interface PagedResponse<T> { results: T[]; count: number; }

const fmt = (n: number | string) =>
  `₹${Number(n).toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;

export default function EarningsDeductionsStep({ cycleId, onNext, onBack }: Props) {
  const t = useT();
  const canOpenLoans = usePermission("settings.edit");   // loans are for Admin only
  const [processing, setProcessing] = useState(false);
  const [processed, setProcessed]   = useState(false);
  const [processErr, setProcessErr] = useState<string | null>(null);
  const [skipped, setSkipped]       = useState<string[]>([]);
  const [showRecomputeConfirm, setShowRecomputeConfirm] = useState(false);

  // Always fetch payslips — if they already exist (cycle previously computed), show results directly.
  const { data: payslipPage, loading, refetch } =
    useFetch<PagedResponse<EmployeePayslip>>(API.payroll.cyclePayslips(cycleId));

  const payslips = payslipPage?.results ?? [];
  // Show results view if user just computed OR if payslips already existed from a prior run
  const showResults = processed || (payslipPage !== null && payslips.length > 0);

  // Eligible-employee selection — only relevant before the first compute; the
  // Recompute button on the results view below is unchanged (always a full
  // reprocess, exactly as before this feature existed).
  const { data: eligibleData } = useFetch<{ results: EligibleEmployee[]; count: number }>(
    showResults ? null : API.payroll.eligibleEmployees(cycleId)
  );
  const eligible = eligibleData?.results ?? [];
  const [selectedIds, setSelectedIds] = useState<Set<string> | null>(null);

  // Default: everyone selected, the moment the eligible list arrives —
  // matches "HR opens payroll processing → all eligible employees are
  // already selected" exactly.
  useEffect(() => {
    if (eligibleData && selectedIds === null) {
      setSelectedIds(new Set(eligibleData.results.map(e => e.employee_id)));
    }
  }, [eligibleData, selectedIds]);

  const selectedCount = selectedIds?.size ?? 0;
  const allSelected = selectedIds !== null && eligible.length > 0 && selectedCount === eligible.length;

  function toggleEmployee(code: string) {
    setSelectedIds(prev => {
      const next = new Set(prev ?? []);
      if (next.has(code)) next.delete(code); else next.add(code);
      return next;
    });
  }

  function toggleSelectAll() {
    setSelectedIds(allSelected ? new Set() : new Set(eligible.map(e => e.employee_id)));
  }

  async function runProcess() {
    setShowRecomputeConfirm(false);
    setProcessing(true);
    setProcessErr(null);
    try {
      // Send an explicit employee_ids list only when HR has deliberately
      // narrowed the selection — "everyone selected" (including before the
      // eligible list has even loaded, e.g. Recompute) omits the field
      // entirely, preserving the exact original all-eligible-employees
      // backend behavior rather than freezing a possibly-stale employee list.
      const body = selectedIds !== null && !allSelected
        ? { employee_ids: Array.from(selectedIds) }
        : undefined;
      const res = await clientApi.post<{ data: ProcessPayrollResult }>(API.payroll.processCycle(cycleId), body);
      setSkipped(res.data.data.skipped ?? []);
      setProcessed(true);
      refetch();
    } catch (error: unknown) {
      const msg = (error as { response?: { data?: { message?: string } } })?.response?.data?.message
        ?? t("Failed to process payroll. Check that the cycle is approved.");
      setProcessErr(msg);
    } finally {
      setProcessing(false);
    }
  }

  // This month's (earned) gross after loss of pay, and what is taken off it, so gross - deductions = net payable.
  const figures    = payslips.map(payslipFigures);
  const totalGross = figures.reduce((s, f) => s + f.earnedGross, 0);
  const totalDed   = figures.reduce((s, f) => s + f.deductionTotal, 0);
  const totalNet   = payslips.reduce((s, p) => s + Number(p.net_pay), 0);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>

      {/* Process trigger card */}
      {!showResults && (
        <div className="card">
          <div className="card-body" style={{ textAlign: "center", padding: "40px 20px" }}>
            <i className="ti ti-calculator" style={{ fontSize: 44, color: "var(--primary)", display: "block", marginBottom: 12 }} />
            <h3 style={{ marginBottom: 8, color: "var(--on-bg)" }}>{t("Compute Payroll")}</h3>
            <p style={{ color: "var(--on-variant)", marginBottom: 20, maxWidth: 440, margin: "0 auto 20px" }}>
              {t("This will calculate salaries for all eligible employees using their CTC, salary structure, and statutory rules for each branch.")}
            </p>

            {eligible.length > 0 && (
              <div style={{ textAlign: "left", maxWidth: 440, margin: "0 auto 20px", border: "1px solid var(--outline-v)", borderRadius: "var(--radius)" }}>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "10px 14px", borderBottom: "1px solid var(--outline-v)" }}>
                  <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, fontWeight: 600, cursor: "pointer" }}>
                    <input type="checkbox" checked={allSelected} onChange={toggleSelectAll} />
                    {t("Select All")}
                  </label>
                  <span style={{ fontSize: 12, color: "var(--on-variant)" }}>
                    {t("Selected: {selected} of {total} employees", { selected: selectedCount, total: eligible.length })}
                  </span>
                </div>
                <div style={{ maxHeight: 220, overflowY: "auto" }}>
                  {eligible.map(emp => (
                    <label
                      key={emp.employee_id}
                      style={{ display: "flex", alignItems: "center", gap: 8, padding: "8px 14px", fontSize: 13, cursor: "pointer", borderBottom: "1px solid var(--outline-v)" }}
                    >
                      <input
                        type="checkbox"
                        checked={selectedIds?.has(emp.employee_id) ?? false}
                        onChange={() => toggleEmployee(emp.employee_id)}
                      />
                      <span style={{ flex: 1 }}>{emp.full_name}</span>
                      <span style={{ color: "var(--on-variant)", fontSize: 12 }}>{emp.department}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}

            {processErr && (
              <div className="alert alert-error" style={{ marginBottom: 16, textAlign: "left" }}>
                <i className="ti ti-alert-circle" />
                <span>{processErr}</span>
              </div>
            )}

            {eligible.length > 0 && selectedCount === 0 && (
              <div className="alert alert-warn" style={{ marginBottom: 16, textAlign: "left" }}>
                <i className="ti ti-alert-triangle" />
                <span>{t("Select at least one employee to process.")}</span>
              </div>
            )}

            <button
              className="btn btn-filled"
              onClick={runProcess}
              // The "must select someone" guard only applies once we actually
              // have a non-empty eligible list to select from — an empty/not-
              // yet-loaded list falls back to the original disabled={processing}
              // behavior rather than a permanently-disabled button.
              disabled={processing || (eligible.length > 0 && selectedCount === 0)}
              style={{ minWidth: 180 }}
            >
              {processing
                ? <><i className="ti ti-loader-2 animate-spin" /> {t("Computing…")}</>
                : <><i className="ti ti-calculator" /> {t("Compute Salaries")}</>}
            </button>
          </div>
        </div>
      )}

      {/* Results */}
      {showResults && (
        <>
          {skipped.length > 0 && (
            <div className="alert alert-warn" style={{ alignItems: "flex-start" }}>
              <i className="ti ti-alert-triangle" />
              <span>
                {skipped.length > 1
                  ? t("{count} employees were skipped — no salary structure or CTC configured: {names}.", { count: skipped.length, names: skipped.join(", ") })
                  : t("{count} employee was skipped — no salary structure or CTC configured: {names}.", { count: skipped.length, names: skipped.join(", ") })}{" "}
                {t("Set up their salary in Employees → Salary tab, then reprocess to include them.")}
              </span>
            </div>
          )}

          {/* Summary row */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 16 }}>
            <div className="stat-card">
              <div className="stat-label">{t("Earned Gross")}</div>
              <div className="stat-value" style={{ color: "var(--primary)" }}>{fmt(totalGross)}</div>
              <div className="stat-sub">{t("{count} employees", { count: payslips.length })}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">{t("Total Deductions")}</div>
              <div className="stat-value" style={{ color: "var(--error)" }}>{fmt(totalDed)}</div>
              <div className="stat-sub">{t("PF + ESI + PT + TDS + other")}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">{t("Net Payable")}</div>
              <div className="stat-value" style={{ color: "var(--success)" }}>{fmt(totalNet)}</div>
              <div className="stat-sub">{t("Gross − Deductions")}</div>
            </div>
          </div>

          {/* Remounted after a recompute, which can bring other instalments onto this payroll */}
          {!processing && canOpenLoans && <CycleLoanRecoveriesCard cycleId={cycleId} onChanged={refetch} />}
          {/* Loans without a fixed EMI: this month's recovery is typed in here */}
          {!processing && canOpenLoans && <FlexibleRecoveryCard cycleId={cycleId} onChanged={refetch} />}

          {/* Earnings table */}
          <div className="card">
            <div className="card-header">
              <div className="card-title"><i className="ti ti-cash" /> {t("Earnings Breakdown")}</div>
              <div style={{ display: "flex", gap: 8 }}>
                <button className="btn btn-outline btn-sm" onClick={() => setShowRecomputeConfirm(true)} disabled={processing}>
                  {processing
                    ? <><i className="ti ti-loader-2 animate-spin" /> {t("Recomputing…")}</>
                    : <><i className="ti ti-calculator" /> {t("Recompute")}</>}
                </button>
                <button className="btn btn-outline btn-sm" onClick={refetch} disabled={processing}>
                  <i className="ti ti-refresh" /> {t("Refresh")}
                </button>
              </div>
            </div>

            {processErr && (
              <div className="alert alert-error" style={{ margin: "0 16px 0", borderRadius: 0 }}>
                <i className="ti ti-alert-circle" />
                <span>{processErr}</span>
              </div>
            )}

            {loading ? (
              <div style={{ padding: "32px", textAlign: "center", color: "var(--on-variant)" }}>
                <i className="ti ti-loader-2 animate-spin" style={{ fontSize: 24 }} />
              </div>
            ) : (
              <div className="table-wrap">
                <EarningsBreakdownTable payslips={payslips} />

                {payslips.length === 0 && !loading && (
                  <div style={{ padding: "32px", textAlign: "center", color: "var(--on-variant)", fontSize: 13 }}>
                    {t("No payslips found. Employees may be missing CTC or salary structure.")}
                  </div>
                )}
              </div>
            )}

            <div style={{ padding: "14px 20px", borderTop: "1px solid var(--outline-v)", display: "flex", justifyContent: "flex-end", gap: 10 }}>
              <BackButton onClick={onBack} />
              <button className="btn btn-filled" onClick={onNext} disabled={payslips.length === 0}>
                {t("Continue")} <i className="ti ti-arrow-right" />
              </button>
            </div>
          </div>
        </>
      )}

      {!showResults && (
        <div style={{ display: "flex", justifyContent: "flex-end", gap: 10, marginTop: 4 }}>
          <BackButton onClick={onBack} />
        </div>
      )}

      {showRecomputeConfirm && (
        <ConfirmModal
          title={t("Recompute payroll?")}
          body={payslips.length === 1
            ? t("This recalculates salaries for all {count} employee in this cycle from scratch, overwriting the current figures — including any manual bonus or reimbursement adjustments already made on these payslips. This cannot be undone.", { count: payslips.length })
            : t("This recalculates salaries for all {count} employees in this cycle from scratch, overwriting the current figures — including any manual bonus or reimbursement adjustments already made on these payslips. This cannot be undone.", { count: payslips.length })}
          confirmLabel={t("Recompute")}
          danger
          saving={processing}
          onConfirm={runProcess}
          onCancel={() => setShowRecomputeConfirm(false)}
        />
      )}
    </div>
  );
}

"use client";

// Payslips on request: the employee sees each month's salary summary (enough to check that pay ran correctly) and asks
// HR for a payslip when they need one. HR prints it, signs and stamps it and uploads the scan, which the employee can then
// download — the only payslip file an employee gets in this mode.

import { useState } from "react";
import { promptDialog } from "@/components/DialogProvider";
import { useFetch } from "@/hooks/useFetch";
import { requestErrorMessage, requestPayslip } from "@/hooks/usePayslipRequests";
import { API } from "@/lib/api/endpoints";
import { API_BASE } from "@/lib/config";
import { tr } from "@/lib/i18n/tr";
import type { EmployeeSalaryTemplate, PayslipSummary } from "@/types/payslipRequests";
import { INR, fmtMonth, type PagedResponse } from "./types";
import PayslipTemplateCard from "./PayslipTemplateCard";

interface PayslipSummaryResponse extends PagedResponse<PayslipSummary> {
  salary_template?: EmployeeSalaryTemplate | null;
}

function RequestCell({ row, busy, onRequest }: { row: PayslipSummary; busy: boolean; onRequest: () => void }) {
  const request = row.request;
  if (request?.status === "issued" && request.has_file) {
    return <a className="btn btn-ghost btn-sm" href={`${API_BASE}${API.payroll.myPayslipRequestFile(request.id)}`}><i className="ti ti-download" /> {tr("Signed payslip")}</a>;
  }
  if (request?.status === "pending") {
    return <span className="badge badge-warning">{tr("Requested — waiting for HR")}</span>;
  }
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4, alignItems: "flex-start" }}>
      {request?.status === "rejected" && <span style={{ fontSize: 11, color: "var(--error)" }}>{tr("Declined: {note}", { note: request.decision_note })}</span>}
      <button className="btn btn-ghost btn-sm" disabled={busy} onClick={onRequest}><i className="ti ti-file-plus" /> {tr("Request payslip")}</button>
    </div>
  );
}

export default function PayslipSummaryView() {
  const { data, refetch } = useFetch<PayslipSummaryResponse>(API.payroll.myPayslips);
  const rows = data?.results ?? [];
  const salaryTemplate = data?.salary_template ?? null;
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function ask(row: PayslipSummary) {
    const reason = await promptDialog({ title: tr("Request payslip for {month}", { month: fmtMonth(row.cycle_start) }),
      inputLabel: tr("Why do you need it? (optional)"), confirmLabel: tr("Send request") });
    if (reason === null) return;
    setBusyId(row.id);
    setError("");
    try {
      await requestPayslip(row.id, reason);
      setMessage(tr("Request sent. HR will upload a signed copy that you can download here."));
      refetch();
    } catch (err: unknown) {
      setError(requestErrorMessage(err, tr("Could not send the request.")));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight" style={{ color: "var(--on-bg)" }}>{tr("Salary summary")}</h1>
        <p className="text-sm mt-1" style={{ color: "var(--on-variant)" }}>
          {tr("Check that each month's salary was processed correctly. For a payslip, send a request and HR will share a signed copy.")}
        </p>
      </div>
      {salaryTemplate && <PayslipTemplateCard template={salaryTemplate} />}
      {message && <div className="alert alert-success">{message}</div>}
      {error && <div className="alert alert-error">{error}</div>}
      {rows.length === 0 ? (
        <div className="empty-state"><div className="empty-state-title">{tr("No salary processed yet")}</div></div>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>{tr("Month")}</th>
                <th style={{ textAlign: "right" }}>{tr("Paid days")}</th>
                <th style={{ textAlign: "right" }}>{tr("Gross pay")}</th>
                <th style={{ textAlign: "right" }}>{tr("Deductions")}</th>
                <th style={{ textAlign: "right" }}>{tr("Net pay")}</th>
                <th>{tr("Payslip")}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(row => (
                <tr key={row.id}>
                  <td>{fmtMonth(row.cycle_start)}</td>
                  <td style={{ textAlign: "right" }}>{Number(row.paid_days)} / {row.total_working_days}</td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{INR(row.gross_earnings)}</td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{INR(row.total_deductions)}</td>
                  <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums", fontWeight: 600 }}>{INR(row.net_pay)}</td>
                  <td><RequestCell row={row} busy={busyId === row.id} onRequest={() => ask(row)} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

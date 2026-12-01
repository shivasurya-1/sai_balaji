"use client";

import { useRef, useState } from "react";
import { promptDialog } from "@/components/DialogProvider";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { declinePayslipRequest, issueSignedPayslip, requestErrorMessage, usePayslipRequests } from "@/hooks/usePayslipRequests";
import { API } from "@/lib/api/endpoints";
import { API_BASE } from "@/lib/config";
import type { PayslipRequestRow, PayslipRequestStatus } from "@/types/payslipRequests";

const STATUS: Record<PayslipRequestStatus, { label: string; badge: string }> = {
  pending: { label: "Waiting", badge: "badge-warning" },
  issued: { label: "Issued", badge: "badge-success" },
  rejected: { label: "Declined", badge: "badge-neutral" },
};

/** Payslip requests from employees: print the payslip, sign and stamp it, upload the scan — or decline with a reason. */
export default function PayslipRequestsTab() {
  const t = useT();
  const canEdit = usePermission("payroll.edit");
  const [status, setStatus] = useState("pending");
  const [page, setPage] = useState(1);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [uploadFor, setUploadFor] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const { data, loading, refetch } = usePayslipRequests(status, page);
  const rows = data?.results ?? [];

  async function run(action: () => Promise<void>, done: string, fallback: string) {
    setError("");
    try {
      await action();
      setMessage(done);
      refetch();
    } catch (err: unknown) {
      setError(requestErrorMessage(err, fallback));
    }
  }

  function pickFile(row: PayslipRequestRow) {
    setUploadFor(row.id);
    fileInput.current?.click();
  }

  async function upload(file: File | undefined) {
    const requestId = uploadFor;
    if (fileInput.current) fileInput.current.value = "";
    if (!file || !requestId) return;
    await run(() => issueSignedPayslip(requestId, file), t("Signed payslip uploaded. The employee can download it now."), t("Could not upload the file."));
    setUploadFor(null);
  }

  async function decline(row: PayslipRequestRow) {
    const note = await promptDialog({ title: t("Decline payslip request"), inputLabel: t("Reason shown to the employee"), confirmLabel: t("Decline") });
    if (!note) return;
    await run(() => declinePayslipRequest(row.id, note), t("Request declined."), t("Could not decline the request."));
  }

  return (
    <div style={{ marginTop: 24 }}>
      <input ref={fileInput} type="file" accept=".pdf,.jpg,.jpeg,.png" style={{ display: "none" }} onChange={e => upload(e.target.files?.[0])} />
      {message && <div className="alert alert-success" style={{ marginBottom: 16 }}>{message}</div>}
      {error && <div className="alert alert-error" style={{ marginBottom: 16 }}>{error}</div>}
      <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap", marginBottom: 20 }}>
        <select className="field-input field-select" style={{ width: 160 }} value={status} onChange={e => { setStatus(e.target.value); setPage(1); }}>
          <option value="pending">{t("Waiting")}</option>
          <option value="issued">{t("Issued")}</option>
          <option value="rejected">{t("Declined")}</option>
          <option value="">{t("All")}</option>
        </select>
        <span style={{ fontSize: 12, color: "var(--on-variant)" }}>{t("Download the payslip, print it, sign and stamp it, then upload the scan (PDF, JPG or PNG, under 5 MB).")}</span>
      </div>
      {loading ? (
        <div style={{ padding: 32, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading…")}</div>
      ) : rows.length === 0 ? (
        <div style={{ padding: 40, textAlign: "center", color: "var(--on-variant)", border: "1.5px dashed var(--outline-v)", borderRadius: "var(--radius)" }}>
          {t("No payslip requests.")}
        </div>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("Employee")}</th>
                <th>{t("Payroll period")}</th>
                <th>{t("Reason")}</th>
                <th>{t("Status")}</th>
                <th>{t("Actions")}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(row => (
                <tr key={row.id}>
                  <td>{row.employee_name} <span style={{ fontFamily: "monospace", fontSize: 12, color: "var(--on-variant)" }}>{row.employee_code}</span></td>
                  <td style={{ fontSize: 12 }}>{row.period}</td>
                  <td style={{ fontSize: 12 }}>{row.reason || "—"}{row.decision_note && <div style={{ color: "var(--on-variant)" }}>{row.decision_note}</div>}</td>
                  <td><span className={`badge ${STATUS[row.status].badge}`}>{t(STATUS[row.status].label)}</span></td>
                  <td style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    <a className="btn btn-ghost btn-sm" href={`${API_BASE}${API.payroll.payslipRequestPdf(row.id)}`}><i className="ti ti-printer" /> {t("Payslip to print")}</a>
                    {row.has_file && <a className="btn btn-ghost btn-sm" href={`${API_BASE}${API.payroll.payslipRequestFile(row.id)}`}><i className="ti ti-file-check" /> {t("Signed copy")}</a>}
                    {canEdit && row.status === "pending" && (
                      <>
                        <button className="btn btn-filled btn-sm" onClick={() => pickFile(row)}><i className="ti ti-upload" /> {t("Upload signed copy")}</button>
                        <button className="btn btn-ghost btn-sm" onClick={() => decline(row)}>{t("Decline")}</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {data && data.total_pages > 1 && (
            <div style={{ display: "flex", justifyContent: "center", gap: 8, marginTop: 14 }}>
              <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>{t("Previous")}</button>
              <button className="btn btn-ghost btn-sm" disabled={page >= data.total_pages} onClick={() => setPage(p => p + 1)}>{t("Next")}</button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

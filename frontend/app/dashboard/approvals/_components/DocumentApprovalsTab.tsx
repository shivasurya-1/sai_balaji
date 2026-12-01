"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { decideDocument, openDocumentFile, useDocumentApprovals } from "@/hooks/useDocumentApprovals";
import { parseApiError } from "@/lib/apiError";
import type { DocumentDecision, DocumentForApproval } from "@/types/documentApprovals";

const LEVELS = ["Branch Admin", "Admin", "SuperAdmin"];

/** Employee documents waiting for this person's level. Branch Admin, Admin and SuperAdmin approve in turn, each a
 * different person; sending a document back asks the employee to upload it again and restarts the chain. */
export default function DocumentApprovalsTab() {
  const t = useT();
  const [page, setPage] = useState(1);
  const { data, loading, refetch } = useDocumentApprovals(page);
  const [sendingBack, setSendingBack] = useState<DocumentForApproval | null>(null);
  const [note, setNote] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);
  const rows = data?.results ?? [];

  async function decide(row: DocumentForApproval, decision: DocumentDecision, reason = "") {
    setBusyId(row.id);
    setMessage(null);
    try {
      const text = await decideDocument(row.id, decision, reason);
      setMessage({ text: text || t("Saved."), isError: false });
      setSendingBack(null);
      setNote("");
      refetch();
    } catch (err: unknown) {
      setMessage({ text: parseApiError(err, t("Could not save the decision.")).message, isError: true });
    } finally {
      setBusyId(null);
    }
  }

  async function view(row: DocumentForApproval) {
    try {
      await openDocumentFile(row.file_path);
    } catch {
      setMessage({ text: t("Could not open the document."), isError: true });
    }
  }

  return (
    <div className="settings-card">
      <h3 style={{ margin: "0 0 4px" }}>{t("Document approvals")}</h3>
      <p style={{ margin: "0 0 12px", fontSize: 13, color: "var(--on-variant)" }}>
        {t("Each document is approved by Branch Admin, then Admin, then SuperAdmin. Open the file before approving.")}
      </p>
      {message && <div className={`alert ${message.isError ? "alert-error" : "alert-success"}`} style={{ marginBottom: 12 }}>{message.text}</div>}
      {loading ? (
        <div style={{ padding: 24, textAlign: "center", color: "var(--on-variant)" }}>{t("Loading…")}</div>
      ) : rows.length === 0 ? (
        <div style={{ padding: 32, textAlign: "center", color: "var(--on-variant)" }}>{t("No documents are waiting for you.")}</div>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("Employee")}</th>
                <th>{t("Branch")}</th>
                <th>{t("Document")}</th>
                <th>{t("Progress")}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map(row => (
                <tr key={row.id}>
                  <td>{row.employee_name} <span style={{ fontFamily: "monospace", fontSize: 12, color: "var(--on-variant)" }}>{row.employee_code}</span></td>
                  <td>{row.branch || "—"}</td>
                  <td>
                    <button className="btn btn-ghost btn-sm" onClick={() => view(row)}><i className="ti ti-eye" /> {row.document_type_display}</button>
                  </td>
                  <td style={{ fontSize: 12 }}>
                    {LEVELS.map((level, index) => (
                      <span key={level} style={{ marginRight: 8, color: index < row.approval_stage ? "var(--success)" : "var(--on-variant)" }}>
                        <i className={`ti ${index < row.approval_stage ? "ti-circle-check" : "ti-circle"}`} /> {t(level)}
                      </span>
                    ))}
                  </td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button className="btn btn-filled btn-sm" disabled={busyId === row.id} onClick={() => decide(row, "approve")}>
                      {t("Approve as {level}", { level: t(row.waiting_for) })}
                    </button>{" "}
                    <button className="btn btn-ghost btn-sm" onClick={() => { setSendingBack(row); setNote(""); }}>{t("Send back")}</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {sendingBack && (
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center", marginTop: 12 }}>
          <b style={{ width: "100%" }}>{t("Send back {name}'s {document}", { name: sendingBack.employee_name, document: sendingBack.document_type_display })}</b>
          <input className="field-input" style={{ flex: 1, minWidth: 220 }} maxLength={500} placeholder={t("What needs correcting?")}
            value={note} onChange={e => setNote(e.target.value)} />
          <button className="btn btn-filled btn-sm" disabled={!note.trim() || busyId === sendingBack.id}
            onClick={() => decide(sendingBack, "send_back", note.trim())}>{t("Send back")}</button>
          <button className="btn btn-ghost btn-sm" onClick={() => setSendingBack(null)}>{t("Cancel")}</button>
        </div>
      )}
      {data && data.total_pages > 1 && (
        <div style={{ display: "flex", justifyContent: "center", gap: 8, marginTop: 14 }}>
          <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>{t("Previous")}</button>
          <span style={{ fontSize: 12, alignSelf: "center" }}>{t("Page {page} of {total}", { page: data.page, total: data.total_pages })}</span>
          <button className="btn btn-ghost btn-sm" disabled={page >= data.total_pages} onClick={() => setPage(p => p + 1)}>{t("Next")}</button>
        </div>
      )}
    </div>
  );
}

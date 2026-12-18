"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";

interface ImportErrorRow {
  row: number;
  employee_code: string;
  error: string;
}

interface ImportPreviewResponse {
  dry_run: boolean;
  total_rows: number;
  valid_count: number;
  error_count: number;
  preview: Record<string, string | number>[];
  errors: ImportErrorRow[];
}

interface Props {
  title: string;
  subtitle: string;
  templateUrl: string;
  templateFilename: string;
  importUrl: string;
  mode: "salary" | "payslips";
  onClose: () => void;
  onImported: (message: string) => void;
}

const fmt = (val: string | number | undefined) => `₹${Number(val ?? 0).toLocaleString("en-IN")}`;

export default function PayrollImportModal({
  title,
  subtitle,
  templateUrl,
  templateFilename,
  importUrl,
  mode,
  onClose,
  onImported,
}: Props) {
  const t = useT();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null);
  const [busy, setBusy] = useState<"template" | "preview" | "commit" | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  async function downloadTemplate() {
    setBusy("template");
    setErrMsg(null);
    try {
      const res = await clientApi.get(templateUrl, { responseType: "blob" });
      const url = URL.createObjectURL(res.data as Blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = templateFilename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch {
      setErrMsg(t("Failed to download template. Please try again."));
    } finally {
      setBusy(null);
    }
  }

  async function runPreview(selectedFile: File) {
    setFile(selectedFile);
    setPreview(null);
    setErrMsg(null);
    setBusy("preview");
    try {
      const fd = new FormData();
      fd.append("file", selectedFile);
      const res = await clientApi.post<{ data: ImportPreviewResponse }>(`${importUrl}?dry_run=1`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setPreview(res.data.data);
    } catch (err: unknown) {
      setErrMsg((err as { message?: string })?.message || t("Could not read file. Check the column headers and try again."));
    } finally {
      setBusy(null);
    }
  }

  async function confirmImport() {
    if (!file) return;
    setBusy("commit");
    setErrMsg(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await clientApi.post<{ message?: string }>(importUrl, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      onImported(res.data.message || t("Import completed successfully."));
    } catch (err: unknown) {
      setErrMsg((err as { message?: string })?.message || t("Import failed. No records were changed."));
    } finally {
      setBusy(null);
    }
  }

  const canConfirm = !!preview && preview.valid_count > 0 && preview.error_count === 0 && busy === null;

  return (
    <Modal
      title={<><i className="ti ti-file-import" style={{ marginRight: 8 }} />{title}</>}
      onClose={onClose}
      maxWidth={680}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={busy === "commit"}>{t("Cancel")}</button>
          <button type="button" className="btn btn-filled" onClick={confirmImport} disabled={!canConfirm}>
            {busy === "commit"
              ? <><i className="ti ti-loader-2 animate-spin" /> {t("Importing…")}</>
              : <><i className="ti ti-check" /> {t("Confirm Import ({count})", { count: preview?.valid_count ?? 0 })}</>}
          </button>
        </>
      }
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
        <p style={{ fontSize: 13, color: "var(--on-variant)", margin: 0 }}>{subtitle}</p>

        {errMsg && (
          <div className="alert alert-error" style={{ marginBottom: 0 }}>
            <i className="ti ti-alert-circle" /><span>{errMsg}</span>
          </div>
        )}

        {/* Step 1: Download Template */}
        <div style={{ padding: "12px 14px", borderRadius: "var(--radius)", border: "1px solid var(--outline-v)", background: "var(--bg-low)", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
          <div>
            <div style={{ fontSize: 13, fontWeight: 600 }}>{t("Step 1 · Download Excel Template")}</div>
            <div style={{ fontSize: 12, color: "var(--on-variant)" }}>{t("Includes required columns and an Instructions sheet.")}</div>
          </div>
          <button type="button" className="btn btn-ghost btn-sm" onClick={downloadTemplate} disabled={busy !== null}>
            {busy === "template" ? <i className="ti ti-loader-2 animate-spin" /> : <i className="ti ti-download" />}
            {t("Download .xlsx")}
          </button>
        </div>

        {/* Step 2: Upload & Preview */}
        <div style={{ padding: "12px 14px", borderRadius: "var(--radius)", border: "1px solid var(--outline-v)", background: "var(--bg-low)" }}>
          <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 6 }}>{t("Step 2 · Upload Filled Sheet (.xlsx or .csv)")}</div>
          <input
            type="file"
            accept=".xlsx,.csv"
            disabled={busy !== null}
            onChange={e => {
              const f = e.target.files?.[0];
              if (f) void runPreview(f);
            }}
            style={{ fontSize: 12 }}
          />
          {busy === "preview" && (
            <div style={{ fontSize: 12, color: "var(--on-variant)", marginTop: 8 }}>
              <i className="ti ti-loader-2 animate-spin" style={{ marginRight: 6 }} />
              {t("Validating rows… nothing has been saved yet.")}
            </div>
          )}
        </div>

        {/* Step 3: Validation & Preview Results */}
        {preview && (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
              <span className="badge badge-success">{t("{count} valid row(s)", { count: preview.valid_count })}</span>
              {preview.error_count > 0 && (
                <span className="badge badge-error">{t("{count} error(s) — fix before importing", { count: preview.error_count })}</span>
              )}
            </div>

            {preview.errors.length > 0 && (
              <div style={{ maxHeight: 160, overflowY: "auto", border: "1px solid var(--error)", borderRadius: "var(--radius)", padding: "8px 12px", background: "var(--error-c)", fontSize: 12 }}>
                {preview.errors.map((e, i) => (
                  <div key={i} style={{ color: "var(--error)", marginBottom: 4 }}>
                    <strong>{t("Row {row}", { row: e.row })}</strong> ({e.employee_code || "—"}): {e.error}
                  </div>
                ))}
              </div>
            )}

            {preview.preview.length > 0 && (
              <div style={{ maxHeight: 200, overflowY: "auto", border: "1px solid var(--outline-v)", borderRadius: "var(--radius)" }}>
                <table className="w-full text-xs">
                  <thead>
                    <tr className="bg-[var(--bg-mid)] border-b border-[var(--outline-v)]">
                      <th className="px-2.5 py-1.5 text-left">{t("Code")}</th>
                      <th className="px-2.5 py-1.5 text-left">{t("Employee")}</th>
                      {mode === "salary" ? (
                        <>
                          <th className="px-2.5 py-1.5 text-right">{t("Monthly CTC")}</th>
                          <th className="px-2.5 py-1.5 text-left">{t("Effective")}</th>
                          <th className="px-2.5 py-1.5 text-left">{t("PF Mode")}</th>
                        </>
                      ) : (
                        <>
                          <th className="px-2.5 py-1.5 text-right">{t("Gross")}</th>
                          <th className="px-2.5 py-1.5 text-right">{t("Deductions")}</th>
                          <th className="px-2.5 py-1.5 text-right">{t("Net Pay")}</th>
                          <th className="px-2.5 py-1.5 text-left">{t("Action")}</th>
                        </>
                      )}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--outline-v)]">
                    {preview.preview.map((r, i) => (
                      <tr key={i}>
                        <td className="px-2.5 py-1.5 font-medium">{String(r.employee_code ?? "")}</td>
                        <td className="px-2.5 py-1.5">{String(r.employee_name ?? "")}</td>
                        {mode === "salary" ? (
                          <>
                            <td className="px-2.5 py-1.5 text-right">{fmt(r.monthly_ctc ?? Number(r.annual_ctc ?? 0) / 12)}</td>
                            <td className="px-2.5 py-1.5">{String(r.effective_from ?? "")}</td>
                            <td className="px-2.5 py-1.5">{String(r.pf_mode ?? "")}</td>
                          </>
                        ) : (
                          <>
                            <td className="px-2.5 py-1.5 text-right">{fmt(r.gross_earnings)}</td>
                            <td className="px-2.5 py-1.5 text-right">{fmt(r.total_deductions)}</td>
                            <td className="px-2.5 py-1.5 text-right font-semibold">{fmt(r.net_pay)}</td>
                            <td className="px-2.5 py-1.5 capitalize">{String(r.action ?? "")}</td>
                          </>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </Modal>
  );
}

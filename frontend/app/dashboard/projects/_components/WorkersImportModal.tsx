"use client";

// Assign many workers to one project from Excel, in two steps: download the sample, then upload it filled in. The sheet is
// checked first and nothing is saved until the person confirms.

import Modal from "@/components/Modal";
import { useToast } from "@/components/ToastProvider";
import { useT } from "@/hooks/useI18n";
import { useWorkersImport } from "@/hooks/useWorkersImport";
import type { Project } from "@/types/projects";
import WorkersImportCheckResult from "./WorkersImportCheckResult";

interface Props {
  project: Project;
  onClose: () => void;
  onImported: () => void;
}

const STEP = "flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[color:var(--outline-v)] bg-[color:var(--bg-low)] px-4 py-3";

export default function WorkersImportModal({ project, onClose, onImported }: Props) {
  const t = useT();
  const { showToast } = useToast();
  const { file, check, busy, error, downloadSample, chooseFile, confirm } = useWorkersImport(project.id, message => {
    showToast(message, "success");
    onImported();
  });
  const canConfirm = busy === null && check !== null && check.errors.length === 0 && check.to_assign > 0;

  return (
    <Modal
      title={t("Import workers to {name}", { name: project.name })}
      onClose={onClose}
      closeDisabled={busy === "save"}
      maxWidth={680}
      scrollBody
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={busy === "save"}>{t("Back")}</button>
          <button type="button" className="btn btn-filled" onClick={confirm} disabled={!canConfirm}>
            {busy === "save" ? t("Importing…") : t("Assign {count} worker(s)", { count: check?.to_assign ?? 0 })}
          </button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <div className={STEP}>
          <div>
            <div className="text-sm font-semibold">{t("1. Download the sample Excel")}</div>
            <div className="text-xs text-[color:var(--on-variant)]">{t("It includes a list of employees, workers and temporary staff with their IDs.")}</div>
          </div>
          <button type="button" className="btn btn-ghost" onClick={downloadSample} disabled={busy !== null}>
            <i className="ti ti-download" /> {busy === "sample" ? t("Downloading…") : t("Download sample")}
          </button>
        </div>
        <div className={STEP}>
          <div className="min-w-0">
            <div className="text-sm font-semibold">{t("2. Upload the filled sheet")}</div>
            <div className="text-xs text-[color:var(--on-variant)] truncate">{file ? file.name : t("Excel (.xlsx), up to 500 people. You can review it before anything is saved.")}</div>
          </div>
          <label className={`btn btn-ghost focus-within:ring-2 ${busy ? "opacity-50 pointer-events-none" : "cursor-pointer"}`}>
            <i className="ti ti-upload" /> {busy === "check" ? t("Checking…") : file ? t("Choose another file") : t("Choose file")}
            <input
              type="file" accept=".xlsx" className="sr-only" disabled={busy !== null}
              onChange={event => {
                const picked = event.target.files?.[0];
                event.target.value = "";   // so the same file can be chosen again after it is corrected
                if (picked) void chooseFile(picked);
              }}
            />
          </label>
        </div>
        {error && <div role="alert" className="alert alert-error" style={{ marginBottom: 0 }}><i className="ti ti-alert-circle" /><span>{error}</span></div>}
        {check && <WorkersImportCheckResult check={check} />}
      </div>
    </Modal>
  );
}

"use client";

import { useT } from "@/hooks/useI18n";
import { useSalaryStatementDownload } from "@/hooks/useSalaryStatementDownload";

interface SalaryStatementDownloadProps {
  cycleId: string;
  /** True once payslips are dispatched: the run can no longer be recomputed, so the hint says so. */
  isLocked?: boolean;
}

/** "Download salary sheet (Excel)" — the month's statement in the client's own salary-sheet layout, to check before paying. */
export default function SalaryStatementDownload({ cycleId, isLocked = false }: SalaryStatementDownloadProps) {
  const t = useT();
  const { download, isBusy, error } = useSalaryStatementDownload(cycleId);

  return (
    <div style={{ padding: "12px 20px", borderTop: "1px solid var(--outline-v)", display: "flex", flexDirection: "column", gap: 6 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <button type="button" className="btn btn-outline btn-sm" onClick={() => void download()} disabled={isBusy}>
          <i className={`ti ${isBusy ? "ti-loader-2 animate-spin" : "ti-file-spreadsheet"}`} />
          {isBusy ? t("Preparing…") : t("Download salary sheet (Excel)")}
        </button>
        <span style={{ fontSize: 12, color: "var(--on-variant)" }}>
          {isLocked
            ? t("Payslips are already dispatched, so this run can no longer be recomputed.")
            : t("Check this sheet before marking the run paid; to change anything go back to Earn. & Deduct.")}
        </span>
      </div>
      {error && <div role="alert" style={{ fontSize: 12, color: "var(--error)" }}>{error}</div>}
    </div>
  );
}

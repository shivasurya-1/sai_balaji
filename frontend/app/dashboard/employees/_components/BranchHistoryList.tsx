"use client";

import { useState } from "react";
import { promptDialog } from "@/components/DialogProvider";
import { useT } from "@/hooks/useI18n";
import { reverseBranchTransfer } from "@/hooks/useBranchTransfer";
import { formatDateSlash } from "@/lib/formatDate";
import type { BranchHistoryRow } from "@/types/branchTransfer";

interface Props {
  employeeCode: string;
  rows: BranchHistoryRow[];
  loading: boolean;
  /** Called after an undo so the history (and the record) can refresh. */
  onChanged: () => void;
}

/** The person's dated master-branch windows, newest first. Only the latest transfer can be undone (asks why first). */
export default function BranchHistoryList({ employeeCode, rows, loading, onChanged }: Props) {
  const t = useT();
  const [isUndoing, setIsUndoing] = useState(false);
  const [undoError, setUndoError] = useState<string | null>(null);
  const latest = rows[0];

  async function undoLatest() {
    if (!latest?.action_id) return;
    const reason = await promptDialog({
      title: t("Undo the move to {branch}?", { branch: latest.branch_name }),
      inputLabel: t("Why is this transfer being undone?"),
      confirmLabel: t("Undo transfer"),
    });
    if (!reason?.trim()) return;
    setIsUndoing(true);
    setUndoError(null);
    try {
      await reverseBranchTransfer(employeeCode, latest.action_id, reason.trim());
      onChanged();
    } catch (err: unknown) {
      setUndoError(err instanceof Error ? err.message : t("Could not undo the transfer."));
    } finally {
      setIsUndoing(false);
    }
  }

  if (loading && rows.length === 0) return <div className="hint">{t("Loading…")}</div>;
  if (rows.length === 0) return <div className="hint">{t("No transfers yet. The person has always been in their current branch.")}</div>;

  return (
    <div>
      {undoError && <div className="alert alert-error" role="alert" style={{ marginBottom: 8 }}>{undoError}</div>}
      {rows.map(row => (
        <div key={row.id} className={`actrow${row.effective_to === null ? " live" : ""}`}>
          <span className="bar" />
          <div className="meta">
            <div className="t1">{row.branch_name}{row.effective_to === null && <span className="chip ok">{t("Current")}</span>}</div>
            <div className="t2">
              {formatDateSlash(row.effective_from)} – {row.effective_to ? formatDateSlash(row.effective_to) : t("now")}
            </div>
          </div>
          {row.id === latest.id && row.action_id && (
            <button type="button" className="rvbtn ghost" onClick={undoLatest} disabled={isUndoing}>
              {isUndoing ? t("Undoing…") : t("Undo")}
            </button>
          )}
        </div>
      ))}
    </div>
  );
}

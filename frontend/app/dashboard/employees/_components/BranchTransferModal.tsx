"use client";

// "Transfer branch" on an employee record (Head Office HR only, never yourself — the server checks both again).
// Applies at once from the effective date; no approval chain. Salary and seat changes stay on their own screens.

import { useState } from "react";
import RefModal from "@/components/employees/RefModal";
import DateInput from "@/components/shared/DateInput";
import { useT } from "@/hooks/useI18n";
import { transferBranch, useActiveBranches, useBranchHistory } from "@/hooks/useBranchTransfer";
import { todayIsoDate } from "@/lib/orgMove";
import type { Employee } from "../_data";
import BranchHistoryList from "./BranchHistoryList";

interface Props {
  employee: Employee;
  onClose: () => void;
  /** Called after a transfer or an undo so the record can refresh. */
  onChanged: () => void;
}

export default function BranchTransferModal({ employee, onClose, onChanged }: Props) {
  const t = useT();
  const history = useBranchHistory(employee.id);
  const { branches } = useActiveBranches();
  const [branchId, setBranchId] = useState("");
  const [effectiveDate, setEffectiveDate] = useState(() => todayIsoDate());
  const [reason, setReason] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const rows = history.data?.results ?? [];
  const openRow = rows.find(row => row.effective_to === null);
  const currentName = openRow?.branch_name || employee.location || "—";
  const choices = branches.filter(branch => (openRow
    ? branch.id !== openRow.branch_id
    : branch.branch_name.trim().toLowerCase() !== currentName.trim().toLowerCase()));

  function refresh() {
    history.refetch();
    onChanged();
  }

  async function submit() {
    if (!branchId) { setFormError(t("Choose the new branch.")); return; }
    if (!effectiveDate) { setFormError(t("Enter the effective date.")); return; }
    if (!reason.trim()) { setFormError(t("Enter a reason for the transfer.")); return; }
    setIsSaving(true);
    setFormError(null);
    try {
      await transferBranch(employee.id, { branch: Number(branchId), effective_date: effectiveDate, reason: reason.trim() });
      setBranchId("");
      setReason("");
      refresh();
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : t("Could not transfer this employee."));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <RefModal
      title={t("Transfer")}
      accent={t("branch")}
      subtitle={t("Payroll pays the whole period from the branch the person is in on the last day of the period. Fingerprints must be enrolled on the new branch's device.")}
      onClose={onClose}
      closeDisabled={isSaving}
      actions={
        <>
          <button className="rvbtn ghost" type="button" onClick={onClose} disabled={isSaving}>{t("Close")}</button>
          <button className="rvbtn pri" type="button" onClick={submit} disabled={isSaving}>
            {isSaving ? t("Transferring…") : t("Transfer")}
          </button>
        </>
      }
    >
      {formError && <div className="alert alert-error" role="alert">{formError}</div>}

      <div className="sechead">{t("TRANSFER")}</div>
      <div className="g3">
        <div className="f">
          <label htmlFor="bt-current">{t("Current branch")}</label>
          <input id="bt-current" className="finput auto" value={currentName} readOnly disabled />
        </div>
        <div className="f">
          <label htmlFor="bt-branch">{t("New branch")} <span className="req">*</span></label>
          <select id="bt-branch" className="finput" value={branchId} onChange={event => setBranchId(event.target.value)}>
            <option value="">{t("Choose a branch")}</option>
            {choices.map(branch => <option key={branch.id} value={String(branch.id)}>{branch.branch_name}</option>)}
          </select>
        </div>
        <div className="f">
          <label htmlFor="bt-date">{t("Effective from")} <span className="req">*</span></label>
          <DateInput id="bt-date" className="finput" value={effectiveDate} onChange={setEffectiveDate} />
        </div>
      </div>
      <div className="f">
        <label htmlFor="bt-reason">{t("Reason")} <span className="req">*</span></label>
        <input id="bt-reason" className="finput" maxLength={100} value={reason} onChange={event => setReason(event.target.value)} />
      </div>

      <div className="sechead">{t("BRANCH HISTORY")}</div>
      <BranchHistoryList employeeCode={employee.id} rows={rows} loading={history.loading} onChanged={refresh} />
    </RefModal>
  );
}

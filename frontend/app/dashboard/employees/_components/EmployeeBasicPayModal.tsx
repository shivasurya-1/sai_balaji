"use client";

// "Basic pay" from the employee drawer: validity (start date, reason), the same salary inputs as Salary Setup (monthly
// CTC, structure, PF, ESI, performance hold), one small box with what a full month pays (from the real payroll engine),
// and the effective-dated record history. Holders of payroll.edit can change and save it; everyone else sees it
// read-only. The server enforces the permission.

import RefModal from "@/components/employees/RefModal";
import SalaryFields from "@/components/payroll/SalaryFields";
import SalaryPreviewBox from "@/components/payroll/SalaryPreviewBox";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { dayBefore, PAY_REASONS, useBasicPayEditor } from "@/hooks/useBasicPayEditor";
import { formatDateSlash } from "@/lib/formatDate";
import { rupees } from "@/lib/salaryFields";
import { fullName, type Employee } from "../_data";
import DateInput from "@/components/shared/DateInput";

export default function EmployeeBasicPayModal({ employee, onClose }: { employee: Employee; onClose: () => void }) {
  const t = useT();
  const canEdit = usePermission("payroll.edit");
  const editor = useBasicPayEditor(employee, onClose);
  const { form, current, rows } = editor;

  const subtitle = current
    ? t("{name} · {code} — record valid from {date} to 31/12/9999.", { name: fullName(employee), code: employee.code, date: formatDateSlash(current.effective_from) })
    : t("{name} · {code} — no pay record yet.", { name: fullName(employee), code: employee.code });

  return (
    <RefModal
      title={t("Basic")} accent={t("pay")} subtitle={subtitle} onClose={onClose} closeDisabled={editor.saving}
      note={
        canEdit
          ? <span style={editor.delimitIsError ? { color: "var(--crit)" } : undefined}>{editor.formError || editor.delimitNote}</span>
          : <span><i className="ti ti-lock" /> {t("Pay records are maintained by Payroll. You can view this record but not change it.")}</span>
      }
      actions={
        <>
          <button className="rvbtn ghost" type="button" onClick={onClose} disabled={editor.saving}>{canEdit ? t("Cancel") : t("Close")}</button>
          {canEdit && (
            <button className="rvbtn pri" type="button" onClick={editor.save} disabled={editor.saving || editor.loading || editor.delimitIsError}>
              {editor.saving ? t("Saving…") : t("Save basic pay")}
            </button>
          )}
        </>
      }
    >
      {editor.loadError && <div className="alert alert-error">{editor.loadError}</div>}

      <div className="sechead">{t("VALIDITY")}</div>
      <div className="g3">
        <div className="f">
          <label>{t("Start date")} <span className="req">*</span></label>
          <DateInput className="finput" value={form.effectiveFrom} disabled={!canEdit} onChange={isoDate => form.setEffectiveFrom(isoDate)} />
        </div>
        <div className="f"><label>{t("End date")}</label><input className="finput auto" disabled value="31/12/9999" readOnly /></div>
        <div className="f">
          <label>{t("Reason for change")}</label>
          <select className="finput" value={form.reason} disabled={!canEdit} onChange={event => form.setReason(event.target.value as typeof form.reason)}>
            {PAY_REASONS.map(option => <option key={option.value} value={option.value}>{t(option.label)}</option>)}
          </select>
        </div>
      </div>

      <div className="sechead">{t("SALARY")}</div>
      <SalaryFields value={form.fields} onChange={form.setFields} structures={editor.structures} isDisabled={!canEdit} showPerformanceHold />
      <SalaryPreviewBox state={editor.preview} />

      <div className="sechead">{t("RECORD HISTORY")}</div>
      {rows.length === 0 ? (
        <div className="hint">{t("No pay record exists for this employee yet.")}</div>
      ) : (
        rows.map((row, index) => {
          const next = rows[index - 1];
          return (
            <div key={row.id} className={`actrow${row.is_active ? " live" : ""}`}>
              <span className="bar" />
              <div className="meta">
                <div className="t1">{rupees(Number(row.annual_ctc) / 12)} {t("a month")}{row.is_active && <span className="chip ok">{t("Current")}</span>}</div>
                <div className="t2">{row.reason_display || "—"} · {row.structure_name || t("Default structure")}</div>
              </div>
              <div className="dates" style={{ textAlign: "right" }}>
                {formatDateSlash(row.effective_from)}
                <div className="actdel">{t("to {date}", { date: next ? formatDateSlash(dayBefore(next.effective_from)) : "31/12/9999" })}</div>
              </div>
            </div>
          );
        })
      )}
    </RefModal>
  );
}

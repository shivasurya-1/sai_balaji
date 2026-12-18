"use client";

import { useState } from "react";
import RefModal from "@/components/employees/RefModal";
import BackButton from "@/components/shared/BackButton";
import { useFetch } from "@/hooks/useFetch";
import { useHrAttendanceSubmit } from "@/hooks/useHrAttendanceSubmit";
import { useT } from "@/hooks/useI18n";
import { API } from "@/lib/api/endpoints";
import { formatDateTime } from "@/lib/formatDate";
import type { CycleAttendanceSummary } from "@/types/payroll";
import AttendanceSummaryTable from "@/app/dashboard/approvals/_components/AttendanceSummaryTable";
import { AttendanceApprovalStyles } from "@/app/dashboard/approvals/_components/attendanceApprovalStyles";

interface Props {
  cycleId: string;
  onNext: () => void;
  onBack: () => void;
}

/** The run's Approval step in "HR only" mode: Admin / HR reviews the same attendance screen managers use, changes days with a
 *  reason, and submits attendance. Continue stays locked until it is submitted. */
export default function HrAttendanceApprovalStep({ cycleId, onNext, onBack }: Props) {
  const t = useT();
  const [isConfirming, setIsConfirming] = useState(false);
  const { data: summary, loading, error, refetch } = useFetch<CycleAttendanceSummary>(API.payroll.attendanceSummary(cycleId));
  const { submit, isSubmitting, submitError } = useHrAttendanceSubmit(cycleId);

  const cycle = summary?.cycle;
  const isSubmitted = !!cycle?.is_submitted;
  const canSubmit = !!cycle?.can_edit_days;

  async function confirmSubmit() {
    if (await submit()) { setIsConfirming(false); refetch(); }
  }

  return (
    <div className="card">
      <AttendanceApprovalStyles />
      <div className="card-header">
        <div className="card-title"><i className="ti ti-user-check" /> {t("Attendance approval")}</div>
        {isSubmitted
          ? <span className="badge badge-success"><i className="ti ti-check" /> {t("Submitted")}</span>
          : <span className="badge badge-warn"><i className="ti ti-clock" /> {t("Waiting for HR")}</span>}
      </div>

      <div className="card-body">
        <p style={{ fontSize: 13, color: "var(--on-variant)", marginTop: 0 }}>
          {t("HR checks and corrects attendance here. Open a person to see each day and change it with a reason; changes are logged and used when payroll is computed.")}
        </p>
        {isSubmitted && cycle && (
          <div className="alert alert-success" style={{ marginBottom: 14 }}>
            <i className="ti ti-circle-check" />
            <span>{t("Submitted by {name} on {date}. Attendance is locked for this run.", {
              name: cycle.submitted_by ?? "—", date: cycle.submitted_at ? formatDateTime(cycle.submitted_at) : "—",
            })}</span>
          </div>
        )}
        {error && <div className="alert alert-error" role="alert">{error}</div>}
        {loading && !summary
          ? <div style={{ padding: 30, textAlign: "center" }}><i className="ti ti-loader-2 animate-spin" /> {t("Loading attendance data…")}</div>
          : summary && <AttendanceSummaryTable summary={summary} cycleId={cycleId} canEditDays={canSubmit} onChanged={refetch} />}
      </div>

      <div style={{ padding: "16px 20px", borderTop: "1px solid var(--outline-v)", display: "flex", justifyContent: "space-between", gap: 10 }}>
        <span style={{ fontSize: 12, color: "var(--on-variant)", alignSelf: "center" }}>
          {isSubmitted ? "" : t("Submit attendance to continue to Earnings & Deductions.")}
        </span>
        <div style={{ display: "flex", gap: 10 }}>
          <BackButton onClick={onBack} />
          {canSubmit && (
            <button type="button" className="btn btn-success" onClick={() => setIsConfirming(true)}>
              <i className="ti ti-send" /> {t("Submit attendance")}
            </button>
          )}
          <button type="button" className="btn btn-filled" onClick={onNext} disabled={!isSubmitted} style={{ opacity: isSubmitted ? 1 : 0.5 }}>
            {t("Continue")} <i className="ti ti-arrow-right" />
          </button>
        </div>
      </div>

      {isConfirming && (
        <RefModal
          title={t("Submit")} accent={t("attendance")} onClose={() => setIsConfirming(false)} closeDisabled={isSubmitting}
          note={submitError ? <span role="alert" style={{ color: "var(--error)", fontSize: 12 }}>{submitError}</span> : null}
          actions={<>
            <button type="button" className="btn btn-ghost" onClick={() => setIsConfirming(false)} disabled={isSubmitting}>{t("Cancel")}</button>
            <button type="button" className="btn btn-filled" onClick={confirmSubmit} disabled={isSubmitting}>
              {isSubmitting ? t("Submitting…") : t("Confirm and submit")}
            </button>
          </>}
        >
          <p style={{ margin: 0, fontSize: 14 }}>
            {t("Attendance for {count} employees will be approved and payroll can be computed. Days cannot be changed afterwards.", { count: summary?.employees.length ?? 0 })}
          </p>
        </RefModal>
      )}
    </div>
  );
}

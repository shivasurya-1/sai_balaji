"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import type { CycleAttendanceSummary } from "@/types/payroll";
import AttendanceTotals from "./AttendanceTotals";
import EmployeeAttendanceRow, { ATTENDANCE_COLUMNS, type EmployeeRow } from "./EmployeeAttendanceRow";

/** Employees who deserve a second look before sign-off: any absence or loss-of-pay day. */
const needsAttention = (employee: EmployeeRow) => employee.absent_days > 0 || employee.lop_days > 0;

interface Props {
  summary: CycleAttendanceSummary;
  cycleId: string;
  /** Admin / HR may change days (HR-only payroll mode, attendance not yet submitted). */
  canEditDays?: boolean;
  /** A day was changed: refresh the summary. */
  onChanged?: () => void;
}

/** A cycle's attendance: totals, search / "needs a look" filter, and one expandable row per employee with the day-by-day list.
 *  Used by Approvals → Attendance Approval and by the payroll run's Approval step. */
export default function AttendanceSummaryTable({ summary, cycleId, canEditDays = false, onChanged }: Props) {
  const t = useT();
  const [query, setQuery] = useState("");
  const [isAttentionOnly, setIsAttentionOnly] = useState(false);

  const allEmployees = summary.employees;
  const attentionCount = allEmployees.filter(needsAttention).length;
  const needle = query.trim().toLowerCase();
  const visibleEmployees = allEmployees.filter(employee =>
    (!isAttentionOnly || needsAttention(employee)) &&
    (!needle || `${employee.full_name} ${employee.employee_id} ${employee.department}`.toLowerCase().includes(needle)));

  if (allEmployees.length === 0) {
    return (
      <div style={{ padding: "40px 20px", textAlign: "center", color: "var(--on-variant)", fontSize: 13 }}>
        {t("No attendance records found for this period.")}
      </div>
    );
  }

  return (
    <>
      <AttendanceTotals employees={allEmployees} />
      <div className="aa-find">
        <div className="aa-find-box">
          <i className="ti ti-search" />
          <input type="search" placeholder={t("Search name, ID or department…")} aria-label={t("Search employees")} value={query} onChange={e => setQuery(e.target.value)} />
        </div>
        <button type="button" className={`aa-filter${isAttentionOnly ? " is-on" : ""}`} aria-pressed={isAttentionOnly} onClick={() => setIsAttentionOnly(v => !v)}>
          <i className="ti ti-alert-triangle" /> {t("Needs a look ({count})", { count: attentionCount })}
        </button>
        <span className="aa-find-count">{t("Showing {shown} of {total}", { shown: visibleEmployees.length, total: allEmployees.length })}</span>
      </div>
      {visibleEmployees.length === 0 ? (
        <div className="aa-empty"><i className="ti ti-mood-check" />{t("Nobody matches. Clear the search or the filter.")}</div>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr style={{ borderBottom: "2px solid var(--outline-v)" }}>
                {ATTENDANCE_COLUMNS.map(h => (
                  <th key={h} style={{ padding: "10px 12px", textAlign: h === "Employee" || h === "Department" ? "left" : "center", color: "var(--on-variant)", fontWeight: 600, whiteSpace: "nowrap", fontSize: 12 }}>
                    {t(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {visibleEmployees.map(emp => (
                <EmployeeAttendanceRow key={emp.employee_uuid} emp={emp} cycleId={cycleId} cycleStart={summary.cycle.cycle_start}
                                       canEditDays={canEditDays} onChanged={onChanged} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

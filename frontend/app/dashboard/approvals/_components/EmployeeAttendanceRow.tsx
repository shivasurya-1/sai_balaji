"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import type { AttendanceSummaryEmployee } from "@/types/payroll";
import EmployeeDailyBreakdown from "./EmployeeDailyBreakdown";

/** Kept under its old name for the components that import it from here. */
export type EmployeeRow = AttendanceSummaryEmployee;

/** Header labels of the summary table, in the order the row renders its cells. */
export const ATTENDANCE_COLUMNS = [
  "Employee", "Department", "Present", "Late", "Half Day", "On Leave", "Absent", "Unpaid Leave", "LOP Days", "Paid Days", "Hrs Worked",
];

function days(value: number | undefined): string {
  if (value === undefined) return "—";
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

function NumCell({ value, color, bold, dim }: {
  value: number | string; color: string; bold?: boolean; dim?: boolean;
}) {
  return (
    <td style={{
      padding: "11px 12px", textAlign: "center", fontVariantNumeric: "tabular-nums",
      fontWeight: bold ? 700 : 500,
      color: dim ? "var(--on-variant)" : color,
      opacity: dim ? 0.35 : 1,
    }}>
      {value}
    </td>
  );
}

interface Props {
  emp: EmployeeRow;
  cycleId: string;
  cycleStart: string;
  /** Admin / HR may change days (HR-only payroll mode, attendance not yet submitted). */
  canEditDays?: boolean;
  /** A day was changed: refresh the summary. */
  onChanged?: () => void;
}

export default function EmployeeAttendanceRow({ emp, cycleId, cycleStart, canEditDays = false, onChanged }: Props) {
  const t = useT();
  const [expanded, setExpanded] = useState(false);
  const leaveLop = emp.leave_lop ?? 0;

  return (
    <>
      <tr onClick={() => setExpanded(e => !e)} style={{ cursor: "pointer", borderBottom: "1px solid var(--outline-v)" }}
          aria-expanded={expanded} aria-label={t("Attendance of {name}", { name: emp.full_name })}>
        <td style={{ padding: "11px 12px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <i className={`ti ti-chevron-${expanded ? "down" : "right"}`} style={{ fontSize: 12, color: "var(--primary)", flexShrink: 0 }} />
            <div>
              <div style={{ fontWeight: 500 }}>{emp.full_name}</div>
              <div style={{ fontSize: 11, color: "var(--on-variant)", marginTop: 1 }}>{emp.employee_id} · {emp.designation}</div>
            </div>
            {emp.lop_days > 0 && !expanded && (
              <span style={{ marginLeft: 6, fontSize: 10, fontWeight: 700, color: "#b91c1c", background: "rgba(185,28,28,0.08)", padding: "1px 7px", borderRadius: 20 }}>
                {t("{count} LOP", { count: days(emp.lop_days) })}
              </span>
            )}
          </div>
        </td>
        <td style={{ padding: "11px 12px", color: "var(--on-variant)", fontSize: 12 }}>{emp.department}</td>
        <NumCell value={emp.present_days}  color="#15803d" />
        <NumCell value={emp.late_days}     color="#b45309" dim={emp.late_days === 0} />
        <NumCell value={emp.half_days}     color="#1d4ed8" dim={emp.half_days === 0} />
        <NumCell value={emp.on_leave_days} color="#6d28d9" dim={emp.on_leave_days === 0} />
        <NumCell value={emp.absent_days}   color="#b91c1c" dim={emp.absent_days === 0} />
        <NumCell value={days(emp.leave_lop)} color="#6d28d9" dim={leaveLop === 0} />
        <NumCell value={days(emp.lop_days)}  color="#b91c1c" bold dim={emp.lop_days === 0} />
        <NumCell value={days(emp.paid_days)} color="#15803d" bold />
        <td style={{ padding: "11px 12px", textAlign: "center", fontVariantNumeric: "tabular-nums", color: "var(--on-variant)", fontSize: 12 }}>
          {emp.working_hours}h
        </td>
      </tr>
      {expanded && (
        <tr style={{ borderBottom: "2px solid var(--primary)" }}>
          <td colSpan={ATTENDANCE_COLUMNS.length} style={{ padding: 0, background: "var(--surface, var(--bg))" }}>
            <EmployeeDailyBreakdown cycleId={cycleId} employeeUuid={emp.employee_uuid} cycleStart={cycleStart}
                                    canEditDays={canEditDays} onChanged={onChanged ?? (() => undefined)} />
          </td>
        </tr>
      )}
    </>
  );
}

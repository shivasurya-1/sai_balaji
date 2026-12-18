"use client";

import { useState, type ReactNode } from "react";
import { useFetch } from "@/hooks/useFetch";
import { useT } from "@/hooks/useI18n";
import { API } from "@/lib/api/endpoints";
import type { AttendanceDaily, AttendanceDailyDay } from "@/types/payroll";
import { AttendanceCreateForm, AttendanceEditForm } from "@/app/dashboard/attendance/_components/AttendanceEditForm";

const STATUS_COLOR: Record<string, string> = {
  present: "#15803d", late: "#b45309", half_day: "#1d4ed8", on_leave: "#6d28d9", weekly_off: "var(--on-variant)",
  holiday: "var(--on-variant)", absent: "#b91c1c", incomplete: "#c2410c", no_record: "var(--on-variant)",
};

const STATUS_BG: Record<string, string> = {
  absent: "rgba(185,28,28,0.06)", incomplete: "rgba(194,65,12,0.05)", weekly_off: "rgba(0,0,0,0.02)", holiday: "rgba(0,0,0,0.02)",
};

const HEAD = { padding: "7px 12px", textAlign: "left" as const, color: "var(--on-variant)", fontWeight: 600, fontSize: 11,
  textTransform: "uppercase" as const, letterSpacing: ".04em", borderBottom: "1px solid var(--outline-v)" };

function fmtDate(iso: string) {
  return new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}

interface Props {
  cycleId: string;
  employeeUuid: string;
  cycleStart: string;
  /** Admin / HR may change days here (HR-only payroll mode, attendance not yet submitted). */
  canEditDays: boolean;
  /** A day was changed: the summary row's figures need refreshing. */
  onChanged: () => void;
}

/** The expanded panel under an employee's attendance row: every day of the period, and (when allowed) the HR day editor. */
export default function EmployeeDailyBreakdown({ cycleId, employeeUuid, cycleStart, canEditDays, onChanged }: Props) {
  const t = useT();
  const [editingDate, setEditingDate] = useState<string | null>(null);
  const { data: daily, loading, refetch } = useFetch<AttendanceDaily>(API.payroll.employeeDailyAttendance(cycleId, employeeUuid));
  const isEditable = canEditDays && !!daily?.state?.can_edit_days;
  const flaggedCount = daily?.days.filter(d => d.is_flagged).length ?? 0;

  function saved() { setEditingDate(null); refetch(); onChanged(); }

  if (loading && !daily) {
    return <div style={{ padding: "16px 48px", fontSize: 12, color: "var(--on-variant)" }}><i className="ti ti-loader-2 animate-spin" /> {t("Loading daily records…")}</div>;
  }
  if (!daily || daily.days.length === 0) {
    return <div style={{ padding: "16px 48px", fontSize: 12, color: "var(--on-variant)" }}>{t("No attendance records found for this period.")}</div>;
  }

  function editor(day: AttendanceDailyDay) {
    const cancel = () => setEditingDate(null);
    return day.record_id
      ? <AttendanceEditForm recordId={day.record_id} initialStatus={day.status} initialClockIn={day.clock_in}
                            initialClockOut={day.clock_out} initialNote={day.note} onSaved={saved} onCancel={cancel} />
      : <AttendanceCreateForm employeeId={employeeUuid} date={day.date} onSaved={saved} onCancel={cancel} />;
  }

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "10px 48px 6px", borderBottom: "1px solid var(--outline-v)" }}>
        <div style={{ fontSize: 12, fontWeight: 600, color: "var(--on-bg)" }}>
          {t("Daily Breakdown — {name}", { name: daily.full_name })}
          {flaggedCount > 0 && (
            <span style={{ marginLeft: 10, fontSize: 11, color: "#b91c1c", fontWeight: 700 }}>
              <i className="ti ti-alert-triangle" style={{ marginRight: 4 }} />
              {flaggedCount > 1 ? t("{count} days flagged", { count: flaggedCount }) : t("{count} day flagged", { count: flaggedCount })}
            </span>
          )}
          {isEditable && <span style={{ marginLeft: 10, fontSize: 11, color: "var(--on-variant)", fontWeight: 400 }}>{t("Every change needs a reason and is logged.")}</span>}
        </div>
        <a href={`/dashboard/attendance?view=employee&employee=${employeeUuid}&month=${cycleStart.slice(0, 7)}`} target="_blank" rel="noopener noreferrer"
           onClick={e => e.stopPropagation()} style={{ fontSize: 12, color: "var(--primary)", textDecoration: "none", display: "inline-flex", alignItems: "center", gap: 4, fontWeight: 500 }}>
          <i className="ti ti-external-link" style={{ fontSize: 12 }} /> {t("Open in Attendance Calendar")}
        </a>
      </div>
      <div style={{ overflowX: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
          <thead>
            <tr>
              <th style={{ ...HEAD, paddingLeft: 48 }}>{t("Date")}</th>
              <th style={HEAD}>{t("Day")}</th>
              <th style={HEAD}>{t("Status")}</th>
              <th style={{ ...HEAD, textAlign: "right" }}>{t("Hours Worked")}</th>
              <th style={{ ...HEAD, paddingRight: 48 }} aria-label={t("Actions")} />
            </tr>
          </thead>
          <tbody>
            {daily.days.map(d => (
              <DayRow key={d.date} day={d} isEditable={isEditable && d.in_window} isEditing={editingDate === d.date}
                      onEdit={() => setEditingDate(d.date)} editor={editor} />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

interface DayRowProps {
  day: AttendanceDailyDay;
  isEditable: boolean;
  isEditing: boolean;
  onEdit: () => void;
  editor: (day: AttendanceDailyDay) => ReactNode;
}

function DayRow({ day: d, isEditable, isEditing, onEdit, editor }: DayRowProps) {
  const t = useT();
  return (
    <>
      <tr data-testid={`day-${d.date}`} style={{ background: STATUS_BG[d.status] ?? "transparent", borderBottom: "1px solid var(--outline-v)",
                   opacity: !d.in_window || d.status === "weekly_off" || d.status === "holiday" ? 0.45 : 1 }}>
        <td style={{ padding: "7px 12px 7px 48px", fontVariantNumeric: "tabular-nums", color: "var(--on-bg)" }}>{fmtDate(d.date)}</td>
        <td style={{ padding: "7px 12px", color: "var(--on-variant)" }}>{d.day}</td>
        <td style={{ padding: "7px 12px" }}>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 5, color: STATUS_COLOR[d.status] ?? "var(--on-variant)", fontWeight: d.is_flagged ? 700 : 400 }}>
            {d.is_flagged && <i className="ti ti-alert-circle" style={{ fontSize: 11 }} />}
            {t(d.status_label)}
          </span>
          {d.leave && <span className="badge badge-neutral" style={{ marginLeft: 6 }}>{d.leave.type}{d.leave.is_unpaid ? ` · ${t("unpaid")}` : ""}</span>}
          {d.hr_changed && <span className="badge badge-info" style={{ marginLeft: 6 }}>{t("Changed by HR")}</span>}
        </td>
        <td style={{ padding: "7px 12px", textAlign: "right", fontVariantNumeric: "tabular-nums", color: d.working_hours > 0 ? "var(--on-bg)" : "var(--on-variant)" }}>
          {d.working_hours > 0 ? `${d.working_hours}h` : "—"}
        </td>
        <td style={{ padding: "4px 48px 4px 12px", textAlign: "right" }}>
          {isEditable && !isEditing && (
            <button type="button" className="btn btn-ghost btn-sm" onClick={onEdit} aria-label={t("Change {date}", { date: d.date })}>
              <i className="ti ti-pencil" /> {t("Change")}
            </button>
          )}
        </td>
      </tr>
      {isEditing && (
        <tr><td colSpan={5} style={{ padding: "12px 48px", background: "var(--bg)" }}>{editor(d)}</td></tr>
      )}
    </>
  );
}

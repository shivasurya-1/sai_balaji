"use client";

import { useT } from "@/hooks/useI18n";
import AttendanceSettings from "@/app/dashboard/attendance/_components/AttendanceSettings";

export default function AttendanceConfigPage() {
  const t = useT();

  return (
    <>
      <div className="page-header">
        <div>
          <div className="page-title">{t("Attendance Rules")}</div>
          <div className="page-sub">{t("Shift timings, late marks, overtime and absence alerts")}</div>
        </div>
      </div>

      <AttendanceSettings />
    </>
  );
}

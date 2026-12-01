import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import type { WeeklyTimesheetSummary } from "@/types/timesheet";
import { FEATURES } from "@/lib/features";

export type WeeklyTimesheet = WeeklyTimesheetSummary;

/** The one-line summary of this week's timesheet shown on the ESS Home and Attendance cards: attendance hours so far and the
 * real timesheet's state (GET /attendance/my-weekly-timesheet/). Filling and submitting happens on the timesheet page
 * (useTimesheetWeek), which the cards link to. */
export function useWeeklyTimesheet() {
  // Sai Balaji: nothing to fetch while timesheets are switched off (lib/features.ts); the cards then show nothing.
  const { data, loading, refetch } = useFetch<WeeklyTimesheetSummary>(FEATURES.timesheets ? API.attendance.myWeeklyTimesheet : null);
  return { data, loading, refetch };
}

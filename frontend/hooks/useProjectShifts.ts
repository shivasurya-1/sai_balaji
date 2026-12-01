"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { ProjectShift, ShiftAvailability } from "@/types/projectShifts";

export function useProjectShifts(projectId: string) {
  return useFetch<ProjectShift[]>(API.projects.shifts(projectId));
}

/** Who is on each shift on `day` (YYYY-MM-DD), and the site's workers on no shift. */
export function useShiftAvailability(projectId: string, day: string) {
  return useFetch<ShiftAvailability>(`${API.projects.shiftAvailability(projectId)}?date=${day}`);
}

export async function addShift(projectId: string, shift: { name: string; start_time: string; end_time: string; workers_needed: number }) {
  await clientApi.post(API.projects.shifts(projectId), shift);
}

export async function assignShift(shiftId: string, employeeIds: string[], effectiveFrom: string) {
  await clientApi.post(API.projects.shiftAssign(shiftId), { employee_ids: employeeIds, effective_from: effectiveFrom });
}

"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { Paginated } from "@/types/projects";

export interface HeldPayRow {
  employee: string;
  employee_name: string;
  employee_code: string;
  total_held: string;
  months: number;
}

/** Employees with performance pay still held (server-scoped to the signed-in person's branch unless admin). */
export function usePerformanceHolds(page: number) {
  return useFetch<Paginated<HeldPayRow>>(`${API.payroll.performanceHolds}?page=${page}`);
}

/** Pay back everything held for one employee as an addition in the given payroll month (YYYY-MM). */
export async function releaseHeldPay(employeeId: string, month: string): Promise<string> {
  const response = await clientApi.post(API.payroll.performanceHoldRelease, { employee: employeeId, month });
  return String(response.data.message ?? "");
}

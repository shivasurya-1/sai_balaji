"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { Paginated } from "@/types/projects";

export interface CompOffGrant {
  id: string;
  employee: string;
  employee_name: string;
  employee_code: string;
  work_date: string;
  days: string;
  days_left: string;
  expires_on: string | null;
  status: "available" | "used" | "expired";
  reason: string;
  granted_by: string;
}

export function useCompOffGrants(page: number) {
  return useFetch<Paginated<CompOffGrant>>(`${API.leave.compOff}?page=${page}`);
}

/** Grants comp off; throws the server's message when it refuses. */
export async function grantCompOff(grant: { employee_code: string; work_date: string; days: "0.5" | "1"; reason: string }): Promise<string> {
  try {
    const response = await clientApi.post(API.leave.compOff, grant);
    return String(response.data.message ?? "");
  } catch (err: unknown) {
    const message = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
    throw new Error(message || "Could not grant comp off.");
  }
}

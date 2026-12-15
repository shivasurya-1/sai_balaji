"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { EmployeeIdFormatSettings, EmployeeIdFormat } from "@/types/employeeIdFormat";

export function useEmployeeIdFormat() {
  return useFetch<EmployeeIdFormat>(API.settings.employeeIdFormat);
}

/** Saves the format; throws the server's message on a refusal. */
export async function saveEmployeeIdFormat(settings: EmployeeIdFormatSettings): Promise<void> {
  try {
    await clientApi.put(API.settings.employeeIdFormat, settings);
  } catch (err: unknown) {
    const message = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
    throw new Error(message || "Could not save the employee ID format.");
  }
}

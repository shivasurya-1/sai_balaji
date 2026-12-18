"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { PunchLocationsResponse } from "@/types/devices";
import type { Paginated, Project } from "@/types/projects";

/** One employee's extra punch locations and the devices that take their punches. Pass null to fetch nothing. */
export function usePunchLocations(employeeUuid: string | null) {
  return useFetch<PunchLocationsResponse>(employeeUuid ? API.devices.punchLocations(employeeUuid) : null);
}

/** Active project sites to choose from (only fetched while editing). */
export function useActiveProjectOptions(isEnabled: boolean) {
  const { data } = useFetch<Paginated<Project>>(isEnabled ? `${API.projects.list}?status=active&page_size=100` : null, { cache: true });
  return data?.results ?? [];
}

/** Replaces the list; throws the server's message on a refusal. */
export async function savePunchLocations(employeeUuid: string, branchIds: number[], projectIds: string[]): Promise<void> {
  try {
    await clientApi.put(API.devices.punchLocations(employeeUuid), { branch_ids: branchIds, project_ids: projectIds });
  } catch (err: unknown) {
    const message = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
    throw new Error(message || "Could not save the punch locations.");
  }
}

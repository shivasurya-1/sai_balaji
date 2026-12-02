"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import type { Device, DeviceEnrollment, UnregisteredDevice } from "@/types/devices";
import type { Paginated, Project } from "@/types/projects";

export interface DeviceFilters {
  search: string;
  showInactive: boolean;
  page: number;
}

/** One page of the registered biometric devices. */
export function useDevices({ search, showInactive, page }: DeviceFilters) {
  const params = new URLSearchParams({ page: String(page) });
  if (search.trim()) params.set("search", search.trim());
  if (!showInactive) params.set("is_active", "true");
  return useFetch<Paginated<Device>>(`${API.devices.list}?${params.toString()}`);
}

/** Thumb registrations on one device. Pass null to fetch nothing. */
export function useDeviceEnrollments(deviceId: string | null, page: number) {
  const url = deviceId ? `${API.devices.enrollments(deviceId)}?page=${page}` : null;
  return useFetch<Paginated<DeviceEnrollment>>(url);
}

/** Devices talking to our server that are not registered yet. */
export function useUnregisteredDevices() {
  return useFetch<{ results: UnregisteredDevice[] }>(API.devices.unregistered);
}

/** Active project sites, for the device form's project dropdown. */
export function useProjectOptions() {
  const { data, loading } = useFetch<Paginated<Project>>(`${API.projects.list}?page_size=100&status=active`, { cache: true });
  return { projects: data?.results ?? [], loading };
}

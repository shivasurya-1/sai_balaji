"use client";

import { useMemo } from "react";
import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { ModuleCode, ModuleListResponse, ModuleState } from "@/types/modules";

export interface ModulesView {
  modules: ModuleState[];
  canEdit: boolean;
  loading: boolean;
  /** False for a module switched off in Settings > Modules. Until the list has loaded every module counts as on. */
  isOn: (code: ModuleCode) => boolean;
  /** True only once the list has loaded and the module is on: use it before asking a module's own API, so a switched-off
   *  module's endpoint (which answers 403) is never called. */
  isConfirmedOn: (code: ModuleCode) => boolean;
  refetch: () => void;
}

/** Which optional modules this company uses. Cached per tab: every menu and page asks for the same small list. */
export function useModules(): ModulesView {
  const { data, loading, refetch } = useFetch<ModuleListResponse>(API.modules.list, { cache: true });
  return useMemo(() => {
    const switchedOff = new Set((data?.modules ?? []).filter(module => !module.enabled).map(module => module.code));
    return {
      modules: data?.modules ?? [],
      canEdit: data?.can_edit ?? false,
      loading,
      isOn: (code: ModuleCode) => !switchedOff.has(code),
      isConfirmedOn: (code: ModuleCode) => data !== null && !switchedOff.has(code),
      refetch,
    };
  }, [data, loading, refetch]);
}

/** Switches a module on or off; throws the server's message on a refusal. */
export async function saveModule(code: ModuleCode, enabled: boolean): Promise<void> {
  try {
    await clientApi.patch(API.modules.switch(code), { enabled });
  } catch (err: unknown) {
    const message = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
    throw new Error(message || "Could not change the module.");
  }
}

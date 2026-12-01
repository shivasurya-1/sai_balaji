"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { LeaveRules } from "@/types/leaveRules";

export function useLeaveRules() {
  return useFetch<LeaveRules>(API.leave.rules);
}

/** Saves the editable fields; throws the server's message on a refusal. */
export async function saveLeaveRules(rules: Omit<LeaveRules, "updated_at" | "can_edit">): Promise<void> {
  try {
    await clientApi.put(API.leave.rules, rules);
  } catch (err: unknown) {
    const message = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
    throw new Error(message || "Could not save the leave rules.");
  }
}

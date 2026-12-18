"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { BranchHistoryRow, BranchOption, BranchTransferPayload } from "@/types/branchTransfer";
import type { Paginated } from "@/types/projects";

/** One employee's dated branch history, newest first. Pass null to fetch nothing. */
export function useBranchHistory(employeeCode: string | null) {
  return useFetch<Paginated<BranchHistoryRow>>(employeeCode ? API.employees.branchTransfer(employeeCode) : null);
}

/** Active branches to transfer into. */
export function useActiveBranches() {
  const { data, loading } = useFetch<Paginated<BranchOption>>(`${API.branches.list}?page_size=100&status=active`, { cache: true });
  return { branches: data?.results ?? [], loading };
}

function serverMessage(err: unknown, fallback: string): Error {
  const message = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
  return new Error(message || fallback);
}

/** Transfers now (no approval chain); throws the server's message on a refusal. */
export async function transferBranch(employeeCode: string, payload: BranchTransferPayload): Promise<void> {
  try {
    await clientApi.post(API.employees.branchTransfer(employeeCode), payload);
  } catch (err: unknown) {
    throw serverMessage(err, "Could not transfer this employee.");
  }
}

/** Undoes one transfer; the server requires a reason. */
export async function reverseBranchTransfer(employeeCode: string, actionId: string, reason: string): Promise<void> {
  try {
    await clientApi.post(API.employees.branchTransferReverse(employeeCode, actionId), { reason });
  } catch (err: unknown) {
    throw serverMessage(err, "Could not undo the transfer.");
  }
}

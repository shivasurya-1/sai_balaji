"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { PayslipRequestRow } from "@/types/payslipRequests";
import type { Paginated } from "@/types/projects";

/** HR queue of payslip requests (server-scoped to the signed-in person's branch unless admin). */
export function usePayslipRequests(status: string, page: number) {
  const params = new URLSearchParams({ page: String(page) });
  if (status) params.set("status", status);
  return useFetch<Paginated<PayslipRequestRow>>(`${API.payroll.payslipRequests}?${params.toString()}`);
}

export async function requestPayslip(payslipId: string, reason: string): Promise<void> {
  await clientApi.post(API.payroll.requestPayslip(payslipId), { reason });
}

/** HR uploads the signed, stamped scan (PDF, JPG or PNG, under 5 MB). */
export async function issueSignedPayslip(requestId: string, file: File): Promise<void> {
  const form = new FormData();
  form.append("file", file);
  await clientApi.post(API.payroll.payslipRequestIssue(requestId), form, { headers: { "Content-Type": "multipart/form-data" } });
}

export async function declinePayslipRequest(requestId: string, note: string): Promise<void> {
  await clientApi.post(API.payroll.payslipRequestReject(requestId), { note });
}

/** The server's message for a failed request, or the fallback. */
export function requestErrorMessage(err: unknown, fallback: string): string {
  return (err as { response?: { data?: { message?: string } } })?.response?.data?.message || fallback;
}

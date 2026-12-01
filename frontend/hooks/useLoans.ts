"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { EmployeeLoanDetail, EmployeeLoan, LoanCreateRequest, LoanType } from "@/types/loans";
import type { Paginated } from "@/types/projects";

export interface LoanFilters {
  search: string;
  status: string;
  page: number;
}

/** One page of loans and salary advances (server-scoped to the signed-in person's branch unless they are an admin). */
export function useLoans({ search, status, page }: LoanFilters) {
  const params = new URLSearchParams({ page: String(page) });
  if (search.trim()) params.set("search", search.trim());
  if (status) params.set("status", status);
  return useFetch<Paginated<EmployeeLoan>>(`${API.payroll.loans}?${params.toString()}`);
}

/** One loan with its instalment schedule. Pass null to fetch nothing. */
export function useLoanDetail(loanId: string | null) {
  return useFetch<EmployeeLoanDetail>(loanId ? API.payroll.loanDetail(loanId) : null);
}

export function useLoanTypes() {
  const { data } = useFetch<LoanType[]>(API.payroll.loanTypes, { cache: true });
  return data ?? [];
}

/** The server's message for a failed request, or the fallback. */
export function loanErrorMessage(err: unknown, fallback: string): string {
  const response = (err as { response?: { data?: { message?: string } } })?.response;
  return response?.data?.message || fallback;
}

export async function createLoan(request: LoanCreateRequest): Promise<EmployeeLoanDetail> {
  const response = await clientApi.post(API.payroll.loans, request);
  return response.data.data as EmployeeLoanDetail; // the API returns the created loan with its schedule
}

export async function forecloseLoan(loanId: string): Promise<void> {
  await clientApi.post(API.payroll.loanForeclose(loanId));
}

export async function postponeEmi(emiId: string): Promise<void> {
  await clientApi.post(API.payroll.loanEmiPostpone(emiId));
}

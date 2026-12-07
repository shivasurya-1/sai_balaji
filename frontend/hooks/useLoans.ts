"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type {
  EmployeeLoan,
  EmployeeLoanDetail,
  LoanAuditEntry,
  LoanCreateRequest,
  LoanRequestRow,
  LoanSummary,
  LoanType,
  LoanTypeWriteRequest,
} from "@/types/loans";
import type { Paginated } from "@/types/projects";

export interface LoanFilters {
  search: string;
  status: string;
  page: number;
}

export interface LoanLogFilters {
  action: string;
  search: string;
  page: number;
}

/** One page of loans and salary advances (server-scoped to the signed-in person's branch unless they are an admin). */
export function useLoans({ search, status, page }: LoanFilters) {
  const params = new URLSearchParams({ page: String(page) });
  if (search.trim()) params.set("search", search.trim());
  if (status) params.set("status", status);
  return useFetch<Paginated<EmployeeLoan>>(`${API.payroll.loans}?${params.toString()}`);
}

export function useLoanSummary() {
  return useFetch<LoanSummary>(API.payroll.loanSummary);
}

/** One loan with its instalment schedule. Pass null to fetch nothing. */
export function useLoanDetail(loanId: string | null) {
  return useFetch<EmployeeLoanDetail>(loanId ? API.payroll.loanDetail(loanId) : null);
}

export function useLoanDetailLogs(loanId: string | null) {
  return useFetch<LoanAuditEntry[]>(loanId ? API.payroll.loanDetailLogs(loanId) : null);
}

export function useLoanLogs({ action, search, page }: LoanLogFilters) {
  const params = new URLSearchParams({ page: String(page) });
  if (action) params.set("action", action);
  if (search.trim()) params.set("search", search.trim());
  return useFetch<Paginated<LoanAuditEntry>>(`${API.payroll.loanLogs}?${params.toString()}`);
}

export function useLoanTypes(includeInactive = false) {
  const url = includeInactive ? `${API.payroll.loanTypes}?include_inactive=1` : API.payroll.loanTypes;
  const query = useFetch<LoanType[]>(url, { cache: !includeInactive });
  return { types: query.data ?? [], loading: query.loading, error: query.error, refetch: query.refetch };
}

/** The server's message for a failed request, or the fallback. */
export function loanErrorMessage(err: unknown, fallback: string): string {
  const response = (err as { response?: { data?: { message?: string } } })?.response;
  return response?.data?.message || fallback;
}

export async function createLoan(request: LoanCreateRequest): Promise<EmployeeLoanDetail> {
  const response = await clientApi.post(API.payroll.loans, request);
  return response.data.data as EmployeeLoanDetail;
}

export async function forecloseLoan(loanId: string): Promise<void> {
  await clientApi.post(API.payroll.loanForeclose(loanId));
}

export async function postponeEmi(emiId: string): Promise<void> {
  await clientApi.post(API.payroll.loanEmiPostpone(emiId));
}

export async function createLoanType(payload: LoanTypeWriteRequest): Promise<LoanType> {
  const response = await clientApi.post(API.payroll.loanTypes, payload);
  return response.data.data as LoanType;
}

export async function updateLoanType(id: string, payload: Partial<LoanTypeWriteRequest>): Promise<LoanType> {
  const response = await clientApi.patch(API.payroll.loanTypeDetail(id), payload);
  return response.data.data as LoanType;
}

/** The signed-in employee's own active & closed loans with EMI schedules. */
export function useMyLoans() {
  return useFetch<EmployeeLoanDetail[]>(API.payroll.myLoans);
}

/** The signed-in employee's own loan / advance requests. */
export function useMyLoanRequests() {
  return useFetch<Paginated<LoanRequestRow>>(API.payroll.myLoanRequests);
}

/** Requests for Admin to decide (server-scoped). */
export function useLoanRequests(status: string, search = "", page = 1) {
  const params = new URLSearchParams({ page: String(page) });
  if (status) params.set("status", status);
  if (search.trim()) params.set("search", search.trim());
  return useFetch<Paginated<LoanRequestRow>>(`${API.payroll.loanRequests}?${params.toString()}`);
}

export async function askForLoan(request: { amount: string; reason: string; requested_installment: string | null }): Promise<void> {
  await clientApi.post(API.payroll.myLoanRequests, request);
}

export async function cancelLoanRequest(id: string): Promise<void> {
  await clientApi.post(API.payroll.cancelMyLoanRequest(id));
}

export async function approveLoanRequest(
  id: string,
  payload: {
    monthly_installment?: string | null;
    tenure_months?: number | null;
    disbursement_date: string;
    note?: string;
    loan_type?: string | null;
  },
): Promise<void> {
  await clientApi.post(API.payroll.approveLoanRequest(id), payload);
}

export async function rejectLoanRequest(id: string, note: string): Promise<void> {
  await clientApi.post(API.payroll.rejectLoanRequest(id), { note });
}

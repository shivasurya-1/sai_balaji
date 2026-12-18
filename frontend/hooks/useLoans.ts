"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import { downloadBlob, filenameFromDisposition } from "@/lib/downloadBlob";
import type {
  CycleFlexibleRecoveries,
  CycleLoanRecoveries,
  EmployeeLoan,
  EmployeeLoanDetail,
  FlexibleLoanCreateRequest,
  LoanAuditEntry,
  LoanChangePreview,
  LoanCreateRequest,
  LoanDocumentKind,
  LoanPaymentRequest,
  LoanPayoff,
  LoanRequestRow,
  LoanSummary,
  LoanTermsRequest,
  LoanTransaction,
  LoanType,
  LoanTypeWriteRequest,
  MyLoan,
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

export async function createLoan(request: LoanCreateRequest | FlexibleLoanCreateRequest): Promise<EmployeeLoanDetail> {
  const response = await clientApi.post(API.payroll.loans, request);
  return response.data.data as EmployeeLoanDetail;
}

/** Deduct another amount this month (0: not paid this month), or from this month on. */
export async function changeInstalment(emiId: string, change: { amount: string; reason: string; from_now_on: boolean }): Promise<void> {
  await clientApi.post(API.payroll.loanEmiAmount(emiId), change);
}

/** The plan as it would become with this month's amount changed. Pass null to ask nothing. */
export function useInstalmentPreview(emiId: string | null, amount: string, fromNowOn: boolean) {
  const params = new URLSearchParams({ amount, from_now_on: String(fromNowOn) });
  return useFetch<LoanChangePreview>(emiId ? `${API.payroll.loanEmiAmountPreview(emiId)}?${params.toString()}` : null);
}

/** The plan as it would become after a part payment. Pass null to ask nothing. */
export function usePaymentPreview(loanId: string | null, amount: string, paidOn: string) {
  const params = new URLSearchParams({ amount, paid_on: paidOn });
  return useFetch<LoanChangePreview>(loanId ? `${API.payroll.loanPaymentPreview(loanId)}?${params.toString()}` : null);
}

/** What settles the loan on a date. Pass null to ask nothing. */
export function useLoanPayoff(loanId: string | null, on: string) {
  return useFetch<LoanPayoff>(loanId && on ? API.payroll.loanPayoff(loanId, on) : null);
}

export function useLoanTransactions(loanId: string) {
  return useFetch<LoanTransaction[]>(API.payroll.loanTransactions(loanId));
}

/** Cash or an online payment instead of a payroll deduction, with its proof. */
export async function recordLoanPayment(loanId: string, payment: LoanPaymentRequest): Promise<void> {
  const body = new FormData();
  Object.entries(payment).forEach(([key, value]) => { if (value !== null) body.append(key, value instanceof File ? value : String(value)); });
  await clientApi.post(API.payroll.loanPayments(loanId), body);
}

export async function voidLoanPayment(paymentId: string, reason: string): Promise<void> {
  await clientApi.post(API.payroll.loanPaymentVoid(paymentId), { reason });
}

async function download(url: string, fallbackName: string): Promise<void> {
  const response = await clientApi.get<Blob>(url, { responseType: "blob" });
  downloadBlob(response.data, filenameFromDisposition(response.headers["content-disposition"] as string | undefined, fallbackName));
}

export function downloadLoanDocument(loanId: string, kind: LoanDocumentKind): Promise<void> {
  return download(API.payroll.loanDocument(loanId, kind), `loan_${kind}.${kind === "excel" ? "xlsx" : "pdf"}`);
}

export function downloadMyLoanStatement(loanId: string): Promise<void> {
  return download(API.payroll.myLoanStatement(loanId), "loan_statement.pdf");
}

export function downloadLoanProof(paymentId: string, name: string): Promise<void> {
  return download(API.payroll.loanPaymentProof(paymentId), name || "proof");
}

/** Every loan matching the list's filters, with its totals and transactions. */
export function exportLoans({ search, status }: { search: string; status: string }): Promise<void> {
  const params = new URLSearchParams();
  if (search.trim()) params.set("search", search.trim());
  if (status) params.set("status", status);
  return download(`${API.payroll.loanExport}?${params.toString()}`, "loans_and_advances.xlsx");
}

/** The loan deductions on a payroll being run. */
export function useCycleLoanRecoveries(cycleId: string) {
  return useFetch<CycleLoanRecoveries>(API.payroll.cycleLoanRecoveries(cycleId));
}

/** Flexible loans (no EMI) of the employees on a payroll being run, with what this payroll recovers. */
export function useCycleFlexibleRecoveries(cycleId: string) {
  return useFetch<CycleFlexibleRecoveries>(API.payroll.cycleFlexibleLoanRecoveries(cycleId));
}

/** Recover `amount` of a flexible loan on this payroll ("0": nothing this month). The server checks balance and net pay. */
export async function saveCycleRecovery(cycleId: string, loanId: string, amount: string): Promise<CycleFlexibleRecoveries> {
  const response = await clientApi.post(API.payroll.cycleFlexibleLoanRecoveries(cycleId), { loan: loanId, amount });
  return response.data.data as CycleFlexibleRecoveries;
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
  return useFetch<MyLoan[]>(API.payroll.myLoans);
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
  payload: LoanTermsRequest & { note: string },
): Promise<void> {
  await clientApi.post(API.payroll.approveLoanRequest(id), payload);
}

export async function rejectLoanRequest(id: string, note: string): Promise<void> {
  await clientApi.post(API.payroll.rejectLoanRequest(id), { note });
}

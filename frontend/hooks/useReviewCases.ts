"use client";

// Reading Review Cases (docs/PERFORMANCE_REVIEW_PLAN.md). Every read goes through useFetch; writes are in reviewCaseActions.ts.

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import type {
  ArrearsPreview, CaseDetail, CaseSummary, Paged, PayOptions, ProbationRow, QuestionnaireOption, ReviewTasksPage, SuggestedPerson, WorkEvidence,
} from "@/types/reviewCase";
import type { EmployeeCaseView } from "@/types/reviewCycle";

/** Admin's list of reviews, newest first; `status` "" means all. */
export function useReviewCaseList(status: string, search: string, page: number) {
  const params = new URLSearchParams({ page: String(page), page_size: "20" });
  if (status) params.set("status", status);
  if (search.trim()) params.set("q", search.trim());
  return useFetch<Paged<CaseSummary>>(`${API.reviews.cases}?${params.toString()}`);
}

/** One review, as the signed-in person may see it (Admin: everything; others: their step + what was shared with them). */
export function useReviewCase(caseId: string | null) {
  return useFetch<CaseDetail | EmployeeCaseView>(caseId ? API.reviews.caseDetail(caseId) : null);
}

/** The likely people to ask about this review's employee, already named (Admin only). */
export function useSuggestedPeople(caseId: string | null) {
  return useFetch<SuggestedPerson[]>(caseId ? API.reviews.casePeople(caseId) : null);
}

/** Questionnaires Admin may attach to a step (optional). Cached: they rarely change. */
export function useQuestionnaires(isEnabled: boolean) {
  return useFetch<Paged<QuestionnaireOption>>(isEnabled ? `${API.reviews.questionnaires}?page_size=50` : null, { cache: true });
}

/** What is waiting for me: input requests, and for Admin the reviews whose next step is theirs. */
export function useReviewTasks() {
  return useFetch<ReviewTasksPage>(`${API.reviews.tasks}?page_size=50`);
}

/** What the person did in the review period: sites, assignments, attendance, leave, goals, past reviews (pay: Admin only). */
export function useWorkEvidence(caseId: string | null) {
  return useFetch<WorkEvidence>(caseId ? API.reviews.caseEvidence(caseId) : null);
}

export const PROBATION_PAGE_SIZE = 25;

/** Probations ending within `days` days, or already ended without a decision (Admin only), optionally searched. */
export function useProbationPipeline(days: number, page: number, search: string, isEnabled: boolean) {
  const query = `days=${days}&page=${page}&page_size=${PROBATION_PAGE_SIZE}&search=${encodeURIComponent(search.trim())}`;
  return useFetch<Paged<ProbationRow> & { joined_from: string }>(isEnabled ? `${API.reviews.probation}?${query}` : null);
}

/** Admin: current CTC, reasons and positions for a pay change or promotion decision. */
export function usePayOptions(caseId: string, isEnabled: boolean) {
  return useFetch<PayOptions>(isEnabled ? API.reviews.casePayOptions(caseId) : null);
}

/** Admin: arrears (or recovery) a back-dated CTC would cause for months already paid. Nothing is saved. */
export function useArrearsPreview(caseId: string, monthlyCtc: string, effectiveFrom: string) {
  // Entered monthly; the arrears endpoint takes the annual figure (monthly x 12).
  const monthly = Number(monthlyCtc.replace(/,/g, "").trim());
  const amount = Number.isFinite(monthly) && monthly > 0 ? String(Math.round(monthly * 12 * 100) / 100) : "";
  const isReady = Number(amount) > 0 && /^\d{4}-\d{2}-\d{2}$/.test(effectiveFrom);
  const query = new URLSearchParams({ annual_ctc: amount, effective_from: effectiveFrom }).toString();
  return useFetch<ArrearsPreview>(isReady ? `${API.reviews.caseArrears(caseId)}?${query}` : null);
}

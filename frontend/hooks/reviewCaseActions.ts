"use client";

// Writing to Review Cases. Each call returns the server's answer or throws; callers show parseApiError(err).message.

import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import type { AnswerValue, CaseDetail, MyStep, PayDecision, ProbationOutcome, StepRequestBody } from "@/types/reviewCase";

interface Envelope<T> { data: T }

export async function startReview(body: { employee: string; title?: string; due_date?: string | null; case_type?: string }): Promise<CaseDetail> {
  const response = await clientApi.post<Envelope<CaseDetail>>(API.reviews.cases, body);
  return response.data.data;
}

export async function sendSteps(caseId: string, people: StepRequestBody[]): Promise<CaseDetail> {
  const response = await clientApi.post<Envelope<CaseDetail>>(API.reviews.caseSteps(caseId), { people });
  return response.data.data;
}

export interface DecisionBody {
  rating: number | null;
  note: string;
  outcome?: ProbationOutcome | PayDecision | "recorded";
  /** New last day of probation, when extending. */
  extend_to?: string;
  /** Pay change / promotion: the date it starts, the new annual CTC, the reason code and (promotion) the new position. */
  effective_date?: string;
  annual_ctc?: string;
  reason?: string;
  position?: string;
}

export async function decideReview(caseId: string, body: DecisionBody): Promise<CaseDetail> {
  const response = await clientApi.post<Envelope<CaseDetail>>(API.reviews.caseDecide(caseId), body);
  return response.data.data;
}

export async function closeReview(caseId: string, reason: string): Promise<CaseDetail> {
  const response = await clientApi.post<Envelope<CaseDetail>>(API.reviews.caseClose(caseId), { reason });
  return response.data.data;
}

export interface StepAnswers {
  answers: Record<string, AnswerValue>;
  rating: number | null;
  comment: string;
}

export async function saveStepDraft(stepId: string, body: StepAnswers): Promise<MyStep> {
  const response = await clientApi.put<Envelope<MyStep>>(API.reviews.request(stepId), body);
  return response.data.data;
}

export async function submitStep(stepId: string, body: StepAnswers): Promise<MyStep> {
  const response = await clientApi.post<Envelope<MyStep>>(API.reviews.requestSubmit(stepId), body);
  return response.data.data;
}

export async function startProbationReview(employee: string): Promise<CaseDetail> {
  const response = await clientApi.post<Envelope<CaseDetail>>(API.reviews.probationStart, { employee });
  return response.data.data;
}

/** Run the daily review rules now; returns the server's sentence (e.g. "2 probation review(s) opened."). */
export async function runReviewAutomation(): Promise<string> {
  const response = await clientApi.post<{ message: string }>(API.reviews.automationRun, {});
  return response.data.message;
}

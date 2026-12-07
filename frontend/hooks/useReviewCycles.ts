"use client";

// Reads for review settings, cycles and the employee's results (useFetch); writes for the same (Admin and employee).

import { useFetch } from "@/hooks/useFetch";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import type { Paged } from "@/types/reviewCase";
import type { BoardRow, CycleData, EmployeeResult, ReviewSettingsData, RuleKind } from "@/types/reviewCycle";

interface Envelope<T> { data: T; message?: string }

export function useReviewSettings() {
  return useFetch<ReviewSettingsData>(API.reviews.settings);
}

export function useCycles(page: number) {
  return useFetch<Paged<CycleData>>(`${API.reviews.cycles}?page=${page}`);
}

export function useCycle(cycleId: string) {
  return useFetch<CycleData>(API.reviews.cycleDetail(cycleId));
}

export function useCycleBoard(cycleId: string, status: string, page: number, isEnabled: boolean) {
  const params = new URLSearchParams({ page: String(page) });
  if (status) params.set("status", status);
  return useFetch<Paged<BoardRow>>(isEnabled ? `${API.reviews.cycleBoard(cycleId)}?${params.toString()}` : null);
}

export function useMyReviewResults() {
  return useFetch<Paged<EmployeeResult>>(API.reviews.myResults);
}

export async function saveReviewSettings(body: Partial<ReviewSettingsData>): Promise<ReviewSettingsData> {
  return (await clientApi.put<Envelope<ReviewSettingsData>>(API.reviews.settings, body)).data.data;
}

export interface QuestionBody { id: string; text: string; kind: "rating" | "text" | "choice"; required: boolean; options?: string[] }

export async function saveQuestionnaire(id: string | null, body: { name: string; description: string; questions: QuestionBody[] }) {
  return id ? clientApi.put(API.reviews.questionnaireDetail(id), body) : clientApi.post(API.reviews.questionnaireCreate, body);
}

export async function retireQuestionnaire(id: string) {
  return clientApi.delete(API.reviews.questionnaireDetail(id));
}

export interface NewCycleBody {
  name: string; period_start: string; period_end: string; due_date?: string;
  exclude_probation: boolean; exclude_on_notice: boolean; joined_before?: string;
}

export async function createCycle(body: NewCycleBody): Promise<CycleData> {
  return (await clientApi.post<Envelope<CycleData>>(API.reviews.cycles, body)).data.data;
}

export async function addCycleRule(cycleId: string, rule: { kind: RuleKind; value: string; label: string; is_exclude: boolean }) {
  return (await clientApi.post<Envelope<CycleData>>(API.reviews.cycleRules(cycleId), rule)).data.data;
}

export async function removeCycleRule(cycleId: string, ruleId: string) {
  return (await clientApi.delete<Envelope<CycleData>>(`${API.reviews.cycleRules(cycleId)}?rule=${encodeURIComponent(ruleId)}`)).data.data;
}

export async function cycleAction(cycleId: string, action: string, reason = ""): Promise<string> {
  return (await clientApi.post<Envelope<CycleData>>(API.reviews.cycleAction(cycleId), { action, reason })).data.message ?? "";
}

export async function shareReviewResult(caseId: string) {
  return clientApi.post(API.reviews.caseShare(caseId));
}

export async function acknowledgeReviewResult(caseId: string): Promise<EmployeeResult> {
  return (await clientApi.post<Envelope<EmployeeResult>>(API.reviews.caseAcknowledge(caseId))).data.data;
}

/** Download a review PDF (the server decides which copy the signed-in person may have). */
export async function downloadReviewPdf(caseId: string, copy: "admin" | "employee", fileName: string) {
  const query = copy === "employee" ? "?copy=employee" : "";
  const response = await clientApi.get<Blob>(`${API.reviews.casePdf(caseId)}${query}`, { responseType: "blob" });
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}

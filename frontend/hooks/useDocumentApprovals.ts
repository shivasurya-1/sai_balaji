"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import clientApi from "@/lib/clientApi";
import type { DocumentDecision, DocumentForApproval } from "@/types/documentApprovals";
import type { Paginated } from "@/types/projects";

/** Documents waiting for the signed-in person's approval level. */
export function useDocumentApprovals(page: number) {
  return useFetch<Paginated<DocumentForApproval>>(`${API.documentApprovals.list}?page=${page}`);
}

export async function decideDocument(docId: number, decision: DocumentDecision, note: string): Promise<string> {
  const response = await clientApi.post(API.documentApprovals.decide(docId), { decision, note });
  return (response.data?.message as string) ?? "";
}

/** Opens the document in a new tab (fetched with the session, so the storage link never reaches the browser). */
export async function openDocumentFile(path: string): Promise<void> {
  const response = await clientApi.get(path, { responseType: "blob" });
  const url = URL.createObjectURL(response.data as Blob);   // responseType "blob" makes data a Blob
  window.open(url, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

"use client";

import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import type { Paginated, Project, SiteAssignment } from "@/types/projects";

export interface ProjectFilters {
  search: string;
  status: string;
  page: number;
}

/** One page of the projects the signed-in person may see (server-scoped to their branch unless they are an admin). */
export function useProjects({ search, status, page }: ProjectFilters) {
  const params = new URLSearchParams({ page: String(page) });
  if (search.trim()) params.set("search", search.trim());
  if (status) params.set("status", status);
  return useFetch<Paginated<Project>>(`${API.projects.list}?${params.toString()}`);
}

/** Workers at one project on a date (YYYY-MM-DD). Pass null to fetch nothing. */
export function useProjectWorkers(projectId: string | null, on: string, page: number) {
  const url = projectId ? `${API.projects.workers(projectId)}?on=${on}&page=${page}` : null;
  return useFetch<Paginated<SiteAssignment>>(url);
}

interface BranchOptionRow { id: number; branch_name: string }

/** Active branches, for the project form's branch dropdown. */
export function useBranchOptions() {
  const { data, loading } = useFetch<Paginated<BranchOptionRow>>(`${API.branches.list}?page_size=50&status=active`, { cache: true });
  return { branches: data?.results ?? [], loading };
}

import { useFetch } from "@/hooks/useFetch";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { API } from "@/lib/api/endpoints";
import type { ApiEmployeeOption } from "@/app/dashboard/branches/_components/_data";

const SEARCH_PAGE_SIZE = 25;

/**
 * Employees matching `search`, found on the server (the directory is paged, so filtering only the first page that was
 * loaded misses most people). Nothing is requested until at least 2 characters are typed. Deactivated accounts are left out.
 */
export function useEmployeeOptionSearch(search: string): { results: ApiEmployeeOption[]; loading: boolean } {
  const term = useDebouncedValue(search.trim(), 300);
  const url = term.length >= 2
    ? `${API.employees.list}?${new URLSearchParams({ search: term, page_size: String(SEARCH_PAGE_SIZE) }).toString()}`
    : null;
  const { data, loading } = useFetch<{ results: ApiEmployeeOption[] }>(url);
  const results = url ? (data?.results ?? []).filter(employee => employee.is_active !== false) : [];
  return { results, loading: !!url && loading };
}

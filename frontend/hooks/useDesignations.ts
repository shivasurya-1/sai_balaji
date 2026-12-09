import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import type { Designation } from "@/types/orgStructure";

/** Names to offer in a designation picker: the active master designations, plus any name already chosen that is no
 *  longer active or listed, so a saved choice never disappears from the screen. */
export function designationNameOptions(designations: Designation[], alreadyChosen: string[] = []): string[] {
  const names = designations.filter(d => d.is_active).map(d => d.name);
  const known = new Set(names.map(name => name.toLowerCase()));
  return [...names, ...alreadyChosen.filter(name => !known.has(name.toLowerCase()))];
}

/** The master designation list (Org chart → Designations). Not cached: a designation added there should show at once. */
export function useDesignations() {
  const { data, loading, error, refetch } = useFetch<Designation[]>(API.orgStructure.designations.list);
  return { designations: Array.isArray(data) ? data : [], loading, error, refetch };
}

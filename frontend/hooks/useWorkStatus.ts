import { useFetch } from "@/hooks/useFetch";
import { useDelayedRefetchOnce } from "@/hooks/useDelayedRefetchOnce";
import { API } from "@/lib/api/endpoints";
import type { WorkStatusResponse } from "@/types/workStatus";
import { FEATURES } from "@/lib/features";

// employeeId omitted → the signed-in employee's own Work Status. The history is paginated (20 per page).
//
// When nothing is stored for the employee yet, the server answers at once and pulls from Project Budgeting in the
// background, flagging the response `sync_pending`. This then refetches ONCE shortly afterwards to pick up what arrived
// (no polling; see useDelayedRefetchOnce). It is always false for someone else's Work Status.
export const useWorkStatus = (employeeId?: string, page: number = 1) => {
  // Sai Balaji: Work Status is switched off with timesheets (lib/features.ts); nothing is fetched.
  const result = useFetch<WorkStatusResponse>(
    FEATURES.timesheets ? `${employeeId ? API.workStatus.employee(employeeId) : API.workStatus.me}?page=${page}` : null
  );
  useDelayedRefetchOnce(result.data?.sync_pending === true, result.refetch);
  return result;
};



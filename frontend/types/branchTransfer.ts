// Branch transfer (backend: accounts/views/branch_transfer.py). Head Office HR only.

/** One dated window of an employee's master branch. `effective_to` null = still current. */
export interface BranchHistoryRow {
  id: string;
  branch_id: number;
  branch_name: string;
  effective_from: string;
  effective_to: string | null;
  /** The transfer that opened this window; null for the starting window (nothing to undo). */
  action_id: string | null;
}

/** POST body. `position` (a seat) and `annual_ctc` are optional on the API; the UI sends neither. */
export interface BranchTransferPayload {
  branch: number;
  effective_date: string;
  reason: string;
}

export interface BranchOption {
  id: number;
  branch_name: string;
}

/** An employee document in the Branch Admin -> Admin -> SuperAdmin approval (backend views/document_approvals.py). */
export interface DocumentForApproval {
  id: number;
  employee_name: string;
  employee_code: string;
  branch: string;
  document_type: string;
  document_type_display: string;
  file_name: string;
  uploaded_at: string;
  verification_status: "pending" | "verified" | "needs_correction";
  verification_note: string;
  /** Levels passed so far (0-3). */
  approval_stage: number;
  /** "Branch Admin", "Admin" or "SuperAdmin"; empty when nothing is waiting. */
  waiting_for: string;
  /** API path that streams the file. */
  file_path: string;
}

export type DocumentDecision = "approve" | "send_back";

export type PromiseKind = "pay_rise" | "work_location" | "promotion" | "other";
export type PromiseStatus = "open" | "kept" | "dropped";
export type PromiseDecision = "kept" | "moved" | "dropped";
export type PromiseView = "due" | "open" | "closed";

/** A promise as it is typed, on the Hire form or for someone already hired. */
export interface PromiseEntry {
  id: string;
  kind: PromiseKind | "";
  details: string;
  /** After how many months from joining it is due, as typed. */
  months: string;
}

/** A saved promise, as the API returns it. */
export interface JoiningPromise {
  id: string;
  employee_id: string;
  employee_name: string;
  joined_on: string | null;
  kind: PromiseKind;
  kind_label: string;
  details: string;
  months: number;
  due_date: string;
  is_date_moved: boolean;
  /** Negative once it is overdue. */
  days_left: number;
  status: PromiseStatus;
  status_label: string;
  note: string;
  recorded_by: string;
  closed_by: string;
  closed_at: string | null;
}

export interface JoiningPromisePage {
  count: number;
  page: number;
  page_size: number;
  total_pages: number;
  results: JoiningPromise[];
  counts: { open: number; due: number; overdue: number };
}

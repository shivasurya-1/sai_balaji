export interface ProjectShift {
  id: string;
  project: string;
  name: string;
  start_time: string;
  end_time: string;
  workers_needed: number;
  is_active: boolean;
}

/** One worker on a day: on leave, absent, present, or "" when attendance is not in yet. */
export interface ShiftWorker {
  id: string;
  name: string;
  code: string;
  status: "on_leave" | "absent" | "present" | "";
}

export interface ShiftAvailabilityRow {
  id: string;
  name: string;
  start_time: string;
  end_time: string;
  workers_needed: number;
  workers: ShiftWorker[];
  available: number;
  short_by: number;
}

export interface ShiftAvailability {
  date: string;
  shifts: ShiftAvailabilityRow[];
  not_on_a_shift: ShiftWorker[];
}

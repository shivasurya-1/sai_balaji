/** One extra-casual-leave slab: present days in a pay period (inclusive range) and the days it adds. */
export interface ExtraClSlab {
  min_present: number;
  max_present: number;
  days: number;
}

/** Company leave and attendance rules (GET/PUT /leave/rules/). */
export interface LeaveRules {
  probation_days: number;
  emergency_leave_max_per_month: number;
  extra_cl_enabled: boolean;
  extra_cl_base_days: number;
  extra_cl_slabs: ExtraClSlab[];
  leave_year_start_month: number;
  sunday_full_day_enabled: boolean;
  sunday_full_day_start: string;
  sunday_full_day_end: string;
  biometric_retention_days: number;
  /** Confirm employees automatically the day after probation ends (no manual confirmation). */
  auto_confirm_after_probation: boolean;
  /** Every leave day a worker takes is loss of pay, whatever the leave type. */
  worker_leave_unpaid: boolean;
  updated_at: string;
  can_edit: boolean;
}

/** Optional modules switched on/off in Settings > Modules (backend/apps/platform_core/services_modules.py). */
export type ModuleCode = "expenses" | "timesheets" | "referrals";

export interface ModuleState {
  code: ModuleCode;
  label: string;
  enabled: boolean;
}

export interface ModuleListResponse {
  modules: ModuleState[];
  can_edit: boolean;
}

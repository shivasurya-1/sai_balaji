// Shapes returned by backend/apps/hrms/serializers_project.py and apps/branch/serializers.py (RegionSerializer).

export type ProjectStatus = "active" | "on_hold" | "completed";

export interface Project {
  id: string;
  code: string;
  name: string;
  branch: number;
  branch_name: string;
  site_address: string;
  start_date: string;
  end_date: string | null;
  project_manager: string | null;
  project_manager_name: string;
  status: ProjectStatus;
  latitude: string | null;
  longitude: string | null;
  geofence_radius_meters: number;
  geofencing_enabled: boolean;
  headcount: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectFormPayload {
  code: string;
  name: string;
  branch: number | null;
  site_address: string;
  start_date: string;
  end_date: string | null;
  project_manager: string | null;
  status: ProjectStatus;
  latitude: string | null;
  longitude: string | null;
  geofence_radius_meters: number;
  geofencing_enabled: boolean;
}

export interface SiteAssignment {
  id: string;
  project: string;
  project_code: string;
  project_name: string;
  employee: string;
  employee_code: string;
  employee_name: string;
  effective_from: string;
  effective_to: string | null;
  reason: string;
  created_at: string;
}

/** One good row of an uploaded worker sheet (backend/apps/hrms/views/project_worker_import.py). */
export interface WorkersImportRow {
  employee_code: string;
  employee_name: string;
  effective_from: string;
  action: "new" | "move" | "already_here";
  moves_from: string;
}

export interface WorkersImportCheck {
  total_rows: number;
  to_assign: number;
  already_here: number;
  rows: WorkersImportRow[];
  errors: { row: number; employee_code: string; error: string }[];
}

export interface Paginated<T> {
  count: number;
  page: number;
  page_size: number;
  total_pages: number;
  results: T[];
}

export interface Region {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
  branch_count: number;
}

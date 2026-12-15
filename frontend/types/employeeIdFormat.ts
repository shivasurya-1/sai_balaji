// Settings > Employee ID: the company's ID format (backend apps/accounts/views/employee_id_scheme.py).

export type EmployeeIdCategory = "employee" | "worker" | "temporary";

export interface EmployeeIdFormatSettings {
  employee_letter: string;
  worker_letter: string;
  temporary_prefix: string;
  sequence_digits: number;
  temporary_digits: number;
  /** Employment type -> category; a type left out is numbered as an employee. */
  type_categories: Record<string, EmployeeIdCategory>;
}

export interface EmployeeIdFormat extends EmployeeIdFormatSettings {
  employment_types: { value: string; label: string; category: EmployeeIdCategory }[];
  categories: { value: EmployeeIdCategory; label: string }[];
  /** The next ID each category would get for someone joining today; null when no employment type uses it. */
  next_ids: Record<EmployeeIdCategory, string | null>;
  updated_at: string;
}

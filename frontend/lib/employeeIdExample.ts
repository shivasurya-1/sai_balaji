// What an ID looks like in a given format, for the live examples on Settings > Employee ID. Mirrors the backend
// (apps/accounts/services_employee_id.py): letter + joining month + 2-digit year + sequence, or prefix + running number.
import type { EmployeeIdCategory, EmployeeIdFormatSettings } from "@/types/employeeIdFormat";

export function exampleEmployeeId(format: EmployeeIdFormatSettings, category: EmployeeIdCategory, joined: Date, sequence: number): string {
  if (category === "temporary") return `${format.temporary_prefix}${String(sequence).padStart(format.temporary_digits, "0")}`;
  const letter = category === "worker" ? format.worker_letter : format.employee_letter;
  const month = String(joined.getMonth() + 1).padStart(2, "0");
  const year = String(joined.getFullYear() % 100).padStart(2, "0");
  return `${letter}${month}${year}${String(sequence).padStart(format.sequence_digits, "0")}`;
}

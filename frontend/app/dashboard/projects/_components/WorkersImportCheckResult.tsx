"use client";

import { useT } from "@/hooks/useI18n";
import { formatDate } from "@/lib/formatDate";
import type { WorkersImportCheck, WorkersImportRow } from "@/types/projects";

/** What the uploaded sheet would do: the rows to fix when there are any, otherwise who will be assigned and from when. */
export default function WorkersImportCheckResult({ check }: { check: WorkersImportCheck }) {
  const t = useT();

  function outcome(row: WorkersImportRow): string {
    if (row.action === "already_here") return t("Already here, no change");
    return row.action === "move" ? t("Moves from {name}", { name: row.moves_from }) : t("New at this site");
  }

  if (check.errors.length > 0) {
    return (
      <div className="flex flex-col gap-2">
        <div className="text-sm font-semibold text-[color:var(--error)]">
          {t("{count} of {total} rows need fixing. Correct them in Excel, then choose the file again.", { count: check.errors.length, total: check.total_rows })}
        </div>
        <ul className="rounded-xl border border-[color:var(--outline-v)] divide-y divide-[color:var(--outline-v)] overflow-y-auto text-xs" style={{ maxHeight: 280 }}>
          {check.errors.map(item => (
            <li key={item.row} className="px-3 py-2">
              <strong>{t("Row {row}", { row: item.row })}{item.employee_code && ` · ${item.employee_code}`}</strong>
              <div className="text-[color:var(--on-variant)]">{item.error}</div>
            </li>
          ))}
        </ul>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <span className="badge badge-success">{t("{count} to assign", { count: check.to_assign })}</span>
        {check.already_here > 0 && <span className="badge badge-neutral">{t("{count} already here", { count: check.already_here })}</span>}
      </div>
      <div className="rounded-xl border border-[color:var(--outline-v)] overflow-auto" style={{ maxHeight: 280 }}>
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-[color:var(--on-variant)]">
              <th className="px-3 py-2">{t("Employee")}</th>
              <th className="px-3 py-2">{t("At this site since")}</th>
              <th className="px-3 py-2">{t("What happens")}</th>
            </tr>
          </thead>
          <tbody>
            {check.rows.map(row => (
              <tr key={row.employee_code} className="border-t border-[color:var(--outline-v)]">
                <td className="px-3 py-2">{row.employee_name} <span className="text-[color:var(--on-variant)]">{row.employee_code}</span></td>
                <td className="px-3 py-2">{formatDate(row.effective_from)}</td>
                <td className="px-3 py-2">{outcome(row)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

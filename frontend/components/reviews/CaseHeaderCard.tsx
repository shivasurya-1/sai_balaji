"use client";

// Who is being reviewed, which review this is, and where it stands.

import CaseStatusChip from "@/components/reviews/CaseStatusChip";
import { useT } from "@/hooks/useI18n";
import type { CaseDetail } from "@/types/reviewCase";

function initials(name: string): string {
  return name.split(" ").filter(Boolean).map(part => part[0]).slice(0, 2).join("").toUpperCase();
}

export default function CaseHeaderCard({ detail }: { detail: CaseDetail }) {
  const t = useT();
  const employee = detail.employee;
  const place = [employee.designation, employee.department, employee.branch].filter(Boolean).join(" · ");
  return (
    <section className="rv-card" aria-label={t("Review of {name}", { name: employee.name })}>
      <div className="rv-who">
        <span className="rv-avatar" aria-hidden="true">{initials(employee.name)}</span>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontSize: 17, fontWeight: 800, color: "var(--ink)" }}>{employee.name}</div>
          <div className="rv-muted">{employee.employee_id}{place ? ` · ${place}` : ""}</div>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <span className="rv-chip"><i className="ti ti-hash" aria-hidden="true" />{detail.number}</span>
          <span className="rv-chip">{t(detail.type_label)}</span>
          {detail.due_date && (
            <span className="rv-chip"><i className="ti ti-calendar" aria-hidden="true" />
              {t("Decide by {date}", { date: new Date(`${detail.due_date}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) })}
            </span>
          )}
          {detail.probation?.end && (
            <span className="rv-chip warn"><i className="ti ti-hourglass" aria-hidden="true" />
              {t("Probation ends {date}", { date: new Date(`${detail.probation.end}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) })}
              {detail.probation.extensions > 0 ? ` · ${t("extended {n}×", { n: detail.probation.extensions })}` : ""}
            </span>
          )}
          {detail.viewer === "admin" && <CaseStatusChip item={detail} />}
        </div>
      </div>
      {detail.title && <div className="rv-muted" style={{ marginTop: 10 }}>{detail.title}</div>}
    </section>
  );
}

"use client";

// "What they did": the person's real work in the review period, gathered by the system (sites, project work, attendance,
// leave, goals, past reviews), so nobody deciding or giving input has to look it up. Pay appears for Admin only.

import type { ReactNode } from "react";
import { useT } from "@/hooks/useI18n";
import { useWorkEvidence } from "@/hooks/useReviewCases";
import type { WorkEvidence } from "@/types/reviewCase";

const shortDate = (iso: string | null) => iso
  ? new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "";
const rupees = (value: number) => `₹${Math.round(value).toLocaleString("en-IN")}`;

function Figure({ label, value, tone }: { label: string; value: ReactNode; tone?: "ok" | "warn" | "crit" }) {
  const colour = tone ? `var(--${tone})` : "var(--ink)";
  return (
    <div style={{ padding: "10px 12px", borderRadius: 12, background: "var(--surface-2)", border: "1px solid var(--line)" }}>
      <div style={{ fontSize: 18, fontWeight: 800, color: colour }}>{value}</div>
      <div className="rv-muted" style={{ fontSize: 11.5 }}>{label}</div>
    </div>
  );
}

function Block({ icon, title, empty, children }: { icon: string; title: string; empty: string | null; children: ReactNode }) {
  return (
    <div style={{ marginTop: 14 }}>
      <div className="rv-q-label" style={{ marginBottom: 6 }}><i className={`ti ${icon}`} aria-hidden="true" /> {title}</div>
      {empty ? <p className="rv-muted" style={{ margin: 0 }}>{empty}</p> : children}
    </div>
  );
}

function AttendanceFigures({ data }: { data: WorkEvidence }) {
  const t = useT();
  const a = data.attendance;
  if (a.working_days === 0) return <p className="rv-muted" style={{ margin: 0 }}>{t("No attendance recorded in this period.")}</p>;
  const percentTone = a.attendance_percent === null ? undefined : a.attendance_percent >= 95 ? "ok" : a.attendance_percent >= 85 ? "warn" : "crit";
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(110px, 1fr))", gap: 8 }}>
      <Figure label={t("Attendance")} value={a.attendance_percent === null ? "—" : `${a.attendance_percent}%`} tone={percentTone} />
      <Figure label={t("Days present")} value={`${a.present_days} / ${a.working_days}`} />
      <Figure label={t("Late marks")} value={a.late_marks} tone={a.late_marks > 5 ? "warn" : undefined} />
      <Figure label={t("Absent days")} value={a.absent_days} tone={a.absent_days > 0 ? "crit" : undefined} />
      <Figure label={t("Sundays worked")} value={a.sundays_worked} />
      <Figure label={t("Overtime")} value={`${a.overtime_hours} h`} />
    </div>
  );
}

export default function EvidencePanel({ caseId }: { caseId: string }) {
  const t = useT();
  const { data, loading } = useWorkEvidence(caseId);
  return (
    <section className="rv-card" aria-labelledby="rv-evidence-title">
      <h3 className="rv-card-title" id="rv-evidence-title"><i className="ti ti-chart-dots-3" aria-hidden="true" /> {t("What they did")}</h3>
      {loading && <p className="rv-muted">{t("Gathering their work…")}</p>}
      {data && <>
        <p className="rv-card-sub">
          {t("{from} to {to}, gathered by the system.", { from: shortDate(data.period.start), to: shortDate(data.period.end) })}
          {data.joined ? ` ${t("Joined {date}.", { date: shortDate(data.joined) })}` : ""}
          {data.current_annual_ctc ? ` ${t("Current CTC {amount} a month.", { amount: rupees(data.current_annual_ctc / 12) })}` : ""}
        </p>
        <AttendanceFigures data={data} />
        <Block icon="ti-building-factory-2" title={t("Project sites")} empty={data.sites.length ? null : t("Not assigned to a site in this period.")}>
          {data.sites.map(site => (
            <div key={`${site.code}-${site.from}`} className="rv-muted" style={{ color: "var(--ink-2)", fontSize: 13, marginBottom: 4 }}>
              <b>{site.project}</b> · {shortDate(site.from)} – {site.to ? shortDate(site.to) : t("today")}
              {site.in_charge ? ` · ${t("in-charge {name}", { name: site.in_charge })}` : ""}
            </div>
          ))}
        </Block>
        {data.assignments.length > 0 && (
          <Block icon="ti-briefcase" title={t("Project work")} empty={null}>
            {data.assignments.map((item, index) => (
              <div key={`${item.project}-${index}`} style={{ fontSize: 13, color: "var(--ink-2)", marginBottom: 4 }}>
                <b>{item.project}</b>{item.role ? ` · ${item.role}` : ""}{item.allocation_percent ? ` · ${item.allocation_percent}%` : ""}
                {item.status ? <span className="rv-chip" style={{ marginLeft: 6 }}>{item.status}</span> : null}
              </div>
            ))}
          </Block>
        )}
        <Block icon="ti-beach" title={t("Leave taken")} empty={data.leave.length ? null : t("No approved leave in this period.")}>
          <div className="rv-choice-row">{data.leave.map(item => <span key={item.type} className="rv-chip">{item.type}: {item.days}</span>)}</div>
        </Block>
        <Block icon="ti-target-arrow" title={t("Goals")} empty={data.goals.total ? null : t("No goals recorded.")}>
          <div className="rv-choice-row">
            <span className="rv-chip ok">{t("{n} completed", { n: data.goals.completed })}</span>
            <span className="rv-chip">{t("{n} on track", { n: data.goals.on_track })}</span>
            {data.goals.at_risk > 0 && <span className="rv-chip warn">{t("{n} at risk", { n: data.goals.at_risk })}</span>}
          </div>
        </Block>
        <Block icon="ti-history" title={t("Earlier reviews")} empty={data.previous_reviews.length ? null : t("No earlier review.")}>
          {data.previous_reviews.map(item => (
            <div key={item.number} style={{ fontSize: 13, color: "var(--ink-2)", marginBottom: 4 }}>
              {item.number} · {shortDate(item.decided_at)}{item.rating ? ` · ${item.rating}/5 ${t(item.rating_label)}` : ""}
            </div>
          ))}
        </Block>
      </>}
    </section>
  );
}

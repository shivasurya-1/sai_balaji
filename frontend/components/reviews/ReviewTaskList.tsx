"use client";

// "My tasks" on reviews: each item opens the review at the right place. Due dates count down in words; overdue items are red.

import Link from "next/link";
import { useT } from "@/hooks/useI18n";
import type { ReviewTask } from "@/types/reviewCase";

const ICONS: Record<ReviewTask["kind"], string> = { input: "ti-message-2-star", next_step: "ti-hand-finger", overdue: "ti-alarm" };

function DueText({ task }: { task: ReviewTask }) {
  const t = useT();
  if (task.days_left === null) return task.detail ? <span className="rv-muted">{task.detail}</span> : null;
  if (task.days_left < 0) return <span className="rv-chip crit">{t("Overdue by {n} days", { n: -task.days_left })}</span>;
  if (task.days_left === 0) return <span className="rv-chip warn">{t("Due today")}</span>;
  return <span className={`rv-chip${task.days_left <= 2 ? " warn" : ""}`}>{t("Due in {n} days", { n: task.days_left })}</span>;
}

interface ReviewTaskListProps {
  tasks: ReviewTask[];
  emptyText: string;
}

export default function ReviewTaskList({ tasks, emptyText }: ReviewTaskListProps) {
  const t = useT();
  if (tasks.length === 0) {
    return <p className="rv-muted" style={{ margin: 0, padding: "14px 0", textAlign: "center" }}><i className="ti ti-mood-smile" aria-hidden="true" /> {emptyText}</p>;
  }
  return (
    <div>
      {tasks.map(task => (
        <Link key={task.id} href={`/dashboard/reviews/${task.case_id}`} className="rv-task">
          <span className={`rv-task-icon${task.kind === "overdue" ? " overdue" : ""}`} aria-hidden="true"><i className={`ti ${ICONS[task.kind]}`} /></span>
          <span style={{ flex: 1, minWidth: 0 }}>
            <span style={{ display: "block", fontWeight: 700, fontSize: 13.5, color: "var(--ink)" }}>{task.title}</span>
            <span className="rv-muted">{task.number}{task.kind === "next_step" && task.detail ? ` · ${task.detail}` : ""}</span>
          </span>
          <DueText task={task} />
          <i className="ti ti-chevron-right" aria-hidden="true" style={{ color: "var(--faint)" }} />
          <span className="sr-only">{t("Open")}</span>
        </Link>
      ))}
    </div>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { useT } from "@/hooks/useI18n";
import { useJoiningPromises } from "@/hooks/useJoiningPromises";
import { formatDate } from "@/lib/formatDate";
import { dueText, PROMISES_DUE_PATH } from "@/lib/joiningPromise";

interface Props {
  /** The dashboards show the card only when something needs a decision; the Employees page keeps it as the way to the list. */
  isHiddenWhenNothingDue?: boolean;
}

const SHOWN = 3;

/** Promises made at joining that fall due within 10 days or are overdue. Draws nothing for people who do not manage employees. */
export default function PromisesDueCard({ isHiddenWhenNothingDue = false }: Props) {
  const t = useT();
  const router = useRouter();
  const { data } = useJoiningPromises({ show: "due", pageSize: SHOWN });
  if (!data || data.counts.open === 0 || (isHiddenWhenNothingDue && data.counts.due === 0)) return null;

  const { due, overdue, open } = data.counts;
  const recorded = open === 1 ? t("1 promise made at joining is on record") : t("{count} promises made at joining are on record", { count: open });
  const waiting = due === 1 ? t("1 promise made at joining needs a decision") : t("{count} promises made at joining need a decision", { count: due });
  const tone = overdue > 0 ? " is-overdue" : due > 0 ? " is-due" : "";
  return (
    <section className={`jp-banner${tone}`} aria-label={t("Promises made at joining")}>
      <span className="jp-icon"><i className="ti ti-bell-ringing" aria-hidden="true" /></span>
      <div className="jp-banner-body">
        <b>{due > 0 ? waiting : recorded}</b>
        {due === 0 && <span>{t("Nothing is due in the next 10 days.")}</span>}
        {data.results.map(promise => (
          <span key={promise.id}>{promise.employee_name} · {t(promise.kind_label)} · {formatDate(promise.due_date)} · <em className={promise.days_left < 0 ? "is-late" : undefined}>{dueText(promise.days_left)}</em></span>
        ))}
        {due > data.results.length && <span>{t("and {count} more", { count: due - data.results.length })}</span>}
      </div>
      <button type="button" className="btn btn-ghost btn-sm" onClick={() => router.push(PROMISES_DUE_PATH)}>{due > 0 ? t("Review") : t("View all")}</button>
    </section>
  );
}

"use client";

// One company review cycle. Draft: choose who is in it and launch. Launched: progress, pause / stop / close, decision board.

import Link from "next/link";
import CycleBoard from "@/components/reviews/CycleBoard";
import { CYCLE_CHIP } from "@/components/reviews/CycleList";
import CycleLive from "@/components/reviews/CycleLive";
import CyclePreviewCard from "@/components/reviews/CyclePreviewCard";
import ScopeRuleBuilder from "@/components/reviews/ScopeRuleBuilder";
import { REVIEW_CSS } from "@/components/reviews/reviewStyles";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";
import { useCycle } from "@/hooks/useReviewCycles";
import { formatDate } from "@/lib/formatDate";

export default function CyclePage({ cycleId }: { cycleId: string }) {
  const t = useT();
  const { data: cycle, loading, error, refetch } = useCycle(cycleId);
  const isDraft = cycle?.status === "draft";
  return (
    <div>
      <style>{REVIEW_CSS}</style>
      <div className="page-header">
        <PageTitle icon="reviews" title={cycle?.name ?? t("Review cycle")}
          sub={cycle ? `${formatDate(cycle.period_start)} – ${formatDate(cycle.period_end)}${cycle.due_date ? ` · ${t("decide by {date}", { date: formatDate(cycle.due_date) })}` : ""}` : ""} />
        <div className="page-actions">
          {cycle && <span className={`rv-chip ${CYCLE_CHIP[cycle.status]}`}>{t(cycle.status_label)}</span>}
          <Link href="/dashboard/reviews/cycles" className="btn btn-ghost"><i className="ti ti-arrow-left" aria-hidden="true" /> {t("Review cycles")}</Link>
        </div>
      </div>
      {loading && !cycle && <p className="rv-muted">{t("Loading…")}</p>}
      {error && !cycle && <div className="alert alert-error">{t("This cycle could not be opened.")}</div>}
      {cycle && isDraft && (
        <div className="rv-grid">
          <ScopeRuleBuilder cycle={cycle} onChanged={refetch} />
          <CyclePreviewCard cycle={cycle} onChanged={refetch} />
        </div>
      )}
      {cycle && !isDraft && (
        <>
          <CycleLive cycle={cycle} onChanged={refetch} />
          <div style={{ marginTop: 16 }}>
            {/* Keyed on status and progress so the board reloads after pause / stop / close. */}
            <CycleBoard key={`${cycle.status}-${cycle.progress.open}-${cycle.progress.decided}-${cycle.progress.closed}`} cycleId={cycle.id} />
          </div>
        </>
      )}
    </div>
  );
}

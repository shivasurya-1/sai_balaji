"use client";

// Company review cycles (Admin only): every cycle with its status and progress, and "New review cycle".

import Link from "next/link";
import { useState } from "react";
import NewCycleModal from "@/components/reviews/NewCycleModal";
import { REVIEW_CSS } from "@/components/reviews/reviewStyles";
import Pagination from "@/components/shared/Pagination";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";
import { useCycles } from "@/hooks/useReviewCycles";
import { formatDate } from "@/lib/formatDate";
import type { CycleStatus } from "@/types/reviewCycle";

export const CYCLE_CHIP: Record<CycleStatus, string> = { draft: "", live: "brand", paused: "warn", closed: "ok", stopped: "crit" };

export default function CycleList() {
  const t = useT();
  const [page, setPage] = useState(1);
  const [isCreating, setIsCreating] = useState(false);
  const { data, loading, error, refetch } = useCycles(page);
  const rows = data?.results ?? [];
  return (
    <div>
      <style>{REVIEW_CSS}</style>
      <div className="page-header">
        <PageTitle icon="reviews" title={t("Review cycles")} sub={t("Review many people at once: choose who is in it, launch, then decide each review.")} />
        <div className="page-actions">
          <Link href="/dashboard/reviews" className="btn btn-ghost"><i className="ti ti-arrow-left" aria-hidden="true" /> {t("Reviews")}</Link>
          <button type="button" className="btn btn-filled" onClick={() => setIsCreating(true)}><i className="ti ti-plus" aria-hidden="true" /> {t("New review cycle")}</button>
        </div>
      </div>
      <section className="rv-card">
        {loading && !data && <p className="rv-muted">{t("Loading…")}</p>}
        {error && !data && <div className="alert alert-error">{t("The cycles could not be loaded.")} <button type="button" className="btn btn-ghost btn-sm" onClick={refetch}>{t("Try again")}</button></div>}
        {data && rows.length === 0 && <p className="rv-muted" style={{ textAlign: "center", padding: 16 }}>{t("No review cycles yet.")}</p>}
        {rows.map(cycle => (
          <Link key={cycle.id} href={`/dashboard/reviews/cycles/${cycle.id}`} className="rv-task">
            <span className="rv-avatar" aria-hidden="true" style={{ width: 38, height: 38 }}><i className="ti ti-calendar-repeat" /></span>
            <span style={{ flex: 1, minWidth: 0 }}>
              <span style={{ display: "block", fontWeight: 700, fontSize: 13.5, color: "var(--ink)" }}>{cycle.name}</span>
              <span className="rv-muted">{formatDate(cycle.period_start)} – {formatDate(cycle.period_end)}</span>
            </span>
            {cycle.status !== "draft" && <span className="rv-muted" style={{ whiteSpace: "nowrap" }}>
              {t("{done} of {total} decided", { done: cycle.progress.decided, total: cycle.progress.total })}</span>}
            <span className={`rv-chip ${CYCLE_CHIP[cycle.status]}`}>{t(cycle.status_label)}</span>
          </Link>
        ))}
        {data && data.count > 20 && <div style={{ marginTop: 12 }}><Pagination page={page} totalPages={Math.ceil(data.count / 20)}
          totalCount={data.count} pageSize={20} itemLabel={t("cycles")} onPageChange={setPage} /></div>}
      </section>
      {isCreating && <NewCycleModal onClose={() => setIsCreating(false)} />}
    </div>
  );
}

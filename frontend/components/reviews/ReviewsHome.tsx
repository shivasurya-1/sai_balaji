"use client";

// Reviews home. Admin: "Start a review", what needs them now, and every review with its status. Anyone else: only their own
// review tasks (they cannot start, see or stop reviews — decision of 3 Dec 2026).

import Link from "next/link";
import { useState } from "react";
import CaseStatusChip from "@/components/reviews/CaseStatusChip";
import ProbationPipeline from "@/components/reviews/ProbationPipeline";
import ReviewTaskList from "@/components/reviews/ReviewTaskList";
import StartReviewModal from "@/components/reviews/StartReviewModal";
import { REVIEW_CSS } from "@/components/reviews/reviewStyles";
import Pagination from "@/components/shared/Pagination";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";
import { useReviewCaseList, useReviewTasks } from "@/hooks/useReviewCases";

const FILTERS = [
  { value: "open", label: "Open" },
  { value: "decided", label: "Decided" },
  { value: "closed", label: "Closed" },
  { value: "", label: "All" },
] as const;

function AdminCases() {
  const t = useT();
  const [status, setStatus] = useState("open");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const { data, loading } = useReviewCaseList(status, search, page);
  const rows = data?.results ?? [];
  return (
    <section className="rv-card" aria-labelledby="rv-all-title">
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
        <h2 className="rv-card-title" id="rv-all-title"><i className="ti ti-list-details" aria-hidden="true" /> {t("All reviews")}</h2>
        <div className="rv-choice-row" role="tablist" aria-label={t("Show")}>
          {FILTERS.map(filter => (
            <button key={filter.label} type="button" role="tab" aria-selected={status === filter.value}
              className={`rv-pill${status === filter.value ? " on" : ""}`} onClick={() => { setStatus(filter.value); setPage(1); }}>
              {t(filter.label)}
            </button>
          ))}
        </div>
      </div>
      <input className="field-input" style={{ margin: "14px 0", maxWidth: 360 }} value={search} aria-label={t("Search reviews")}
        placeholder={t("Search by name, employee ID or review number")} onChange={event => { setSearch(event.target.value); setPage(1); }} />
      {loading && <p className="rv-muted">{t("Loading…")}</p>}
      {!loading && rows.length === 0 && <p className="rv-muted" style={{ textAlign: "center", padding: 16 }}>{t("No reviews here yet.")}</p>}
      {rows.map(item => (
        <Link key={item.id} href={`/dashboard/reviews/${item.id}`} className="rv-task">
          <span className="rv-avatar" aria-hidden="true" style={{ width: 38, height: 38, fontSize: 13 }}>
            {item.employee.name.split(" ").map(part => part[0]).slice(0, 2).join("")}
          </span>
          <span style={{ flex: 1, minWidth: 0 }}>
            <span style={{ display: "block", fontWeight: 700, fontSize: 13.5, color: "var(--ink)" }}>{item.employee.name}</span>
            <span className="rv-muted">{item.number} · {item.title} · {item.employee.branch || item.employee.designation}</span>
          </span>
          <span className="rv-muted" style={{ whiteSpace: "nowrap" }}>{t("{n} in", { n: item.received ?? 0 })}</span>
          <CaseStatusChip item={item} />
        </Link>
      ))}
      {data && data.count > 20 && (
        <div style={{ marginTop: 12 }}><Pagination page={page} totalPages={Math.ceil(data.count / 20)} totalCount={data.count} pageSize={20}
          itemLabel={t("reviews")} onPageChange={setPage} /></div>
      )}
    </section>
  );
}

export default function ReviewsHome() {
  const t = useT();
  const { data: tasks, loading } = useReviewTasks();
  const [isStarting, setIsStarting] = useState(false);
  const isAdmin = tasks?.is_review_admin ?? false;
  const all = tasks?.results ?? [];
  const mine = all.filter(task => task.kind === "input");
  const needsAdmin = all.filter(task => task.kind !== "input");

  return (
    <div>
      <style>{REVIEW_CSS}</style>
      <div className="page-header">
        <PageTitle icon="reviews" title={t("Reviews")}
          sub={isAdmin ? t("Start a review, choose whose view to ask and what they may see, then decide — all in one place.")
            : t("Reviews where your view has been asked for.")} />
        <div className="page-actions">
          <Link href="/dashboard/reviews/mine" className="btn btn-ghost"><i className="ti ti-award" aria-hidden="true" /> {t("My results")}</Link>
          {isAdmin && <>
            <Link href="/dashboard/reviews/cycles" className="btn btn-ghost"><i className="ti ti-calendar-repeat" aria-hidden="true" /> {t("Review cycles")}</Link>
            <Link href="/dashboard/reviews/settings" className="btn btn-ghost"><i className="ti ti-settings" aria-hidden="true" /> {t("Settings")}</Link>
            <button type="button" className="btn btn-filled" onClick={() => setIsStarting(true)}>
              <i className="ti ti-plus" aria-hidden="true" /> {t("Start a review")}
            </button>
          </>}
        </div>
      </div>
      {loading && <p className="rv-muted">{t("Loading…")}</p>}
      {!loading && isAdmin && (
        <section className="rv-card" aria-labelledby="rv-needs-title">
          <h2 className="rv-card-title" id="rv-needs-title"><i className="ti ti-hand-finger" aria-hidden="true" /> {t("Needs you now")}</h2>
          <p className="rv-card-sub">{t("Reviews whose next step is yours, and requests that are overdue.")}</p>
          <ReviewTaskList tasks={needsAdmin} emptyText={t("Nothing needs you right now.")} />
        </section>
      )}
      {!loading && (mine.length > 0 || !isAdmin) && (
        <section className="rv-card" aria-labelledby="rv-mine-title">
          <h2 className="rv-card-title" id="rv-mine-title"><i className="ti ti-message-2-star" aria-hidden="true" /> {t("Your input is requested")}</h2>
          <ReviewTaskList tasks={mine} emptyText={t("No one is waiting for your input.")} />
        </section>
      )}
      {!loading && isAdmin && <ProbationPipeline />}
      {!loading && isAdmin && <AdminCases />}
      {isStarting && <StartReviewModal onClose={() => setIsStarting(false)} />}
    </div>
  );
}

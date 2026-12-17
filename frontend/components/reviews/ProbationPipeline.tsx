"use client";

// Admin's probation pipeline: whose probation ends soon (or already ended without a decision), with their review if one is
// open. The system opens each review a week before the end and alerts Admin; "Start review" opens one earlier by hand.

import { useState } from "react";
import { useRouter } from "next/navigation";
import { runReviewAutomation, startProbationReview } from "@/hooks/reviewCaseActions";
import { useT } from "@/hooks/useI18n";
import { PROBATION_PAGE_SIZE, useProbationPipeline } from "@/hooks/useReviewCases";
import Pagination from "@/components/shared/Pagination";
import { formatDate } from "@/lib/formatDate";
import { parseApiError } from "@/lib/apiError";
import type { ProbationRow } from "@/types/reviewCase";

const WINDOWS = [30, 60, 90] as const;

function DaysChip({ row }: { row: ProbationRow }) {
  const t = useT();
  if (row.days_left < 0) return <span className="rv-chip crit">{t("Ended {n} days ago — undecided", { n: -row.days_left })}</span>;
  if (row.days_left === 0) return <span className="rv-chip warn">{t("Ends today")}</span>;
  return <span className={`rv-chip${row.days_left <= 7 ? " warn" : ""}`}>{t("Ends in {n} days", { n: row.days_left })}</span>;
}

export default function ProbationPipeline() {
  const t = useT();
  const router = useRouter();
  const [days, setDays] = useState<number>(30);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const { data, loading, error, refetch } = useProbationPipeline(days, page, search, true);
  const [busyId, setBusyId] = useState("");
  const [message, setMessage] = useState("");
  const rows = data?.results ?? [];

  async function start(row: ProbationRow) {
    setBusyId(row.employee.id); setMessage("");
    try {
      const created = await startProbationReview(row.employee.employee_id);
      router.push(`/dashboard/reviews/${created.id}`);
    } catch (err) {
      setMessage(parseApiError(err, t("The review could not be started.")).message);
      setBusyId("");
    }
  }

  async function runNow() {
    setBusyId("run"); setMessage("");
    try {
      setMessage(await runReviewAutomation());
      refetch();
    } catch (err) {
      setMessage(parseApiError(err, t("The checks could not run.")).message);
    } finally {
      setBusyId("");
    }
  }

  return (
    <section className="rv-card" aria-labelledby="rv-probation-title">
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
        <h2 className="rv-card-title" id="rv-probation-title"><i className="ti ti-hourglass" aria-hidden="true" /> {t("Probation ending")}</h2>
        <div className="rv-choice-row" style={{ alignItems: "center" }}>
          {WINDOWS.map(window => (
            <button key={window} type="button" className={`rv-pill${days === window ? " on" : ""}`} aria-pressed={days === window}
              onClick={() => { setDays(window); setPage(1); }}>{t("Next {n} days", { n: window })}</button>
          ))}
          <button type="button" className="btn btn-ghost btn-sm" disabled={busyId === "run"} onClick={runNow}>
            <i className={`ti ${busyId === "run" ? "ti-loader-2 spin" : "ti-player-play"}`} aria-hidden="true" /> {t("Run checks now")}
          </button>
        </div>
      </div>
      <p className="rv-card-sub">{t("A review opens by itself a week before each probation ends, and you are alerted. Nobody is confirmed until you decide.")}
        {data?.joined_from && ` ${t("Only people who joined on or after {date} are listed; change the date in Settings › Reviews.", { date: formatDate(data.joined_from) })}`}
      </p>
      <input className="field-input" style={{ margin: "0 0 14px", maxWidth: 360 }} value={search} aria-label={t("Search probation list")}
        placeholder={t("Search by name or employee ID")} onChange={event => { setSearch(event.target.value); setPage(1); }} />
      {message && <div className="alert alert-info" style={{ marginBottom: 12 }}>{message}</div>}
      {loading && <p className="rv-muted">{t("Loading…")}</p>}
      {!loading && error && (
        <div className="alert alert-error" role="alert" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
          <span>{t("The probation list could not be loaded.")}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={refetch}>{t("Try again")}</button>
        </div>
      )}
      {!loading && !error && rows.length === 0 && <p className="rv-muted" style={{ textAlign: "center", padding: 12 }}>{t("No probation ends in this period.")}</p>}
      {rows.map(row => (
        <div key={row.employee.id} className="rv-task" style={{ cursor: "default" }}>
          <span className="rv-task-icon" aria-hidden="true"><i className="ti ti-user-check" /></span>
          <span style={{ flex: 1, minWidth: 0 }}>
            <span style={{ display: "block", fontWeight: 700, fontSize: 13.5, color: "var(--ink)" }}>{row.employee.name}</span>
            <span className="rv-muted">
              {row.employee.employee_id} · {row.employee.designation || row.employee.branch}
              {" · "}{new Date(`${row.probation_end}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}
              {row.extensions > 0 ? ` · ${t("extended {n}×", { n: row.extensions })}` : ""}
            </span>
          </span>
          <DaysChip row={row} />
          {row.case_id
            ? <button type="button" className="btn btn-ghost btn-sm" onClick={() => router.push(`/dashboard/reviews/${row.case_id}`)}>{t("Open review")}</button>
            : <button type="button" className="btn btn-filled btn-sm" disabled={busyId === row.employee.id} onClick={() => start(row)}>{t("Start review")}</button>}
        </div>
      ))}
      {data && data.count > PROBATION_PAGE_SIZE && (
        <div style={{ marginTop: 12 }}>
          <Pagination page={page} totalPages={Math.ceil(data.count / PROBATION_PAGE_SIZE)} totalCount={data.count}
            pageSize={PROBATION_PAGE_SIZE} itemLabel={t("people")} onPageChange={setPage} />
        </div>
      )}
    </section>
  );
}

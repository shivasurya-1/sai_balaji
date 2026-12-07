"use client";

// The decision board of a launched cycle: every review in it, how many inputs are in, the rating and whether it is shared.

import Link from "next/link";
import { useState } from "react";
import Pagination from "@/components/shared/Pagination";
import { useT } from "@/hooks/useI18n";
import { useCycleBoard } from "@/hooks/useReviewCycles";

const BOARD_PAGE_SIZE = 50;
const FILTERS = [
  { value: "", label: "All" },
  { value: "open", label: "Open" },
  { value: "decided", label: "Decided" },
  { value: "closed", label: "Closed" },
] as const;

export default function CycleBoard({ cycleId }: { cycleId: string }) {
  const t = useT();
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const { data, loading } = useCycleBoard(cycleId, status, page, true);
  const rows = data?.results ?? [];
  return (
    <section className="rv-card" aria-labelledby="cy-board-title">
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center", marginBottom: 10 }}>
        <h2 className="rv-card-title" id="cy-board-title"><i className="ti ti-layout-board" aria-hidden="true" /> {t("Decision board")}</h2>
        <div className="rv-choice-row" role="tablist" aria-label={t("Show")}>
          {FILTERS.map(filter => (
            <button key={filter.label} type="button" role="tab" aria-selected={status === filter.value}
              className={`rv-pill${status === filter.value ? " on" : ""}`} onClick={() => { setStatus(filter.value); setPage(1); }}>{t(filter.label)}</button>
          ))}
        </div>
      </div>
      {loading && !data && <p className="rv-muted">{t("Loading…")}</p>}
      {data && rows.length === 0 && <p className="rv-muted" style={{ textAlign: "center", padding: 12 }}>{t("No reviews here.")}</p>}
      {rows.map(row => (
        <Link key={row.id} href={`/dashboard/reviews/${row.id}`} className="rv-task">
          <span style={{ flex: 1, minWidth: 0 }}>
            <span style={{ display: "block", fontWeight: 700, fontSize: 13.5, color: "var(--ink)" }}>{row.employee.name}</span>
            <span className="rv-muted">{row.number} · {row.employee.employee_id} · {row.employee.branch || row.employee.designation}</span>
          </span>
          <span className="rv-muted" style={{ whiteSpace: "nowrap" }}>{t("{n} in", { n: row.received })}{row.waiting ? ` · ${t("{n} waiting", { n: row.waiting })}` : ""}</span>
          {row.rating && <span className="rv-chip ok">{row.rating}/5 · {t(row.rating_label)}</span>}
          {row.shared && <span className="rv-chip"><i className="ti ti-send" aria-hidden="true" /> {t("Shared")}</span>}
          <span className={`rv-chip ${row.status === "open" ? "warn" : row.status === "decided" ? "ok" : ""}`}>{t(row.status === "open" ? "Open" : row.status === "decided" ? "Decided" : "Closed")}</span>
        </Link>
      ))}
      {data && data.count > BOARD_PAGE_SIZE && <div style={{ marginTop: 12 }}><Pagination page={page} totalPages={Math.ceil(data.count / BOARD_PAGE_SIZE)}
        totalCount={data.count} pageSize={BOARD_PAGE_SIZE} itemLabel={t("reviews")} onPageChange={setPage} /></div>}
    </section>
  );
}

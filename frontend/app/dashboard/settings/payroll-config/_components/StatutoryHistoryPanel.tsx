"use client";

import { useFetch } from "@/hooks/useFetch";
import { useT } from "@/hooks/useI18n";
import { API } from "@/lib/api/endpoints";
import { formatDate } from "@/lib/formatDate";
import type { StatutoryRevisionEntry } from "@/types/payroll";

interface Props {
  configId: string;
  refreshKey: number;
}

export default function StatutoryHistoryPanel({ configId, refreshKey }: Props) {
  const t = useT();
  const { data: revisions, loading } = useFetch<StatutoryRevisionEntry[]>(
    `${API.payroll.statutoryRevisions(configId)}?v=${refreshKey}`,
  );

  if (loading) {
    return (
      <div className="px-5 py-4 text-xs text-[var(--outline)]">
        <i className="ti ti-loader-2 animate-spin mr-1.5" /> {t("Loading rate history…")}
      </div>
    );
  }

  if (!revisions || revisions.length === 0) {
    return (
      <div className="px-5 py-4 text-xs text-[var(--outline)] bg-[var(--bg-low)] border-b border-[var(--outline-v)]">
        {t("No dated rate revisions recorded yet. Your next save will start the effective-dated audit trail.")}
      </div>
    );
  }

  return (
    <div className="px-5 py-4 bg-[var(--bg-low)] border-b border-[var(--outline-v)] space-y-2.5">
      <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--on-variant)]">
        {t("Effective-Dated Rate History")}
      </div>
      {revisions.map((rev, idx) => (
        <div
          key={`${rev.effective_from ?? "init"}-${idx}`}
          className="rounded-lg border border-[var(--outline-v)] bg-[var(--surface)] px-3.5 py-2.5 text-[12px]"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-[var(--on-bg)]">
              {rev.effective_from ? formatDate(rev.effective_from) : t("Initial")}
              {rev.effective_to ? ` → ${formatDate(rev.effective_to)}` : ` → ${t("Current")}`}
            </span>
            {rev.verified_by_name && (
              <span className="text-[11px] text-[var(--outline)]">
                {t("Verified by {name}", { name: rev.verified_by_name })}
                {rev.verified_on ? ` · ${formatDate(rev.verified_on)}` : ""}
              </span>
            )}
          </div>
          {(rev.source_citation || rev.change_note) && (
            <div className="text-[11px] text-[var(--on-variant)] mt-1">
              {[rev.source_citation, rev.change_note].filter(Boolean).join(" — ")}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

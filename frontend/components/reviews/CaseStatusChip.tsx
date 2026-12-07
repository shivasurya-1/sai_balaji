"use client";

// Review status in words and colour: Open (waiting on someone / your next step), Decided, Closed.

import { useT } from "@/hooks/useI18n";
import type { CaseSummary } from "@/types/reviewCase";

export default function CaseStatusChip({ item }: { item: CaseSummary }) {
  const t = useT();
  if (item.status === "decided") return <span className="rv-chip ok"><i className="ti ti-circle-check" aria-hidden="true" /> {t("Decided")}</span>;
  if (item.status === "closed") return <span className="rv-chip"><i className="ti ti-archive" aria-hidden="true" /> {t("Closed")}</span>;
  if (item.needs_next_step) return <span className="rv-chip brand"><i className="ti ti-hand-finger" aria-hidden="true" /> {t("Your next step")}</span>;
  return <span className="rv-chip warn"><i className="ti ti-hourglass" aria-hidden="true" /> {t("Waiting on {count}", { count: item.waiting ?? 0 })}</span>;
}

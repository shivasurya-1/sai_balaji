"use client";

// "My review results": every review result Admin has shared with me, newest first. Nothing about who said what.

import Link from "next/link";
import ResultCard from "@/components/reviews/ResultCard";
import { REVIEW_CSS } from "@/components/reviews/reviewStyles";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";
import { useMyReviewResults } from "@/hooks/useReviewCycles";

export default function MyReviewResults() {
  const t = useT();
  const { data, loading, error, refetch } = useMyReviewResults();
  const results = data?.results ?? [];
  return (
    <div>
      <style>{REVIEW_CSS}</style>
      <div className="page-header">
        <PageTitle icon="reviews" title={t("My review results")} sub={t("The results of your reviews, once Admin shares them with you.")} />
        <div className="page-actions"><Link href="/dashboard/reviews" className="btn btn-ghost"><i className="ti ti-arrow-left" aria-hidden="true" /> {t("Reviews")}</Link></div>
      </div>
      {loading && !data && <p className="rv-muted">{t("Loading…")}</p>}
      {error && !data && <div className="alert alert-error">{t("Your results could not be loaded.")} <button type="button" className="btn btn-ghost btn-sm" onClick={refetch}>{t("Try again")}</button></div>}
      {data && results.length === 0 && <section className="rv-card"><p className="rv-muted" style={{ margin: 0, textAlign: "center" }}>{t("No results have been shared with you yet.")}</p></section>}
      {results.map(result => <ResultCard key={result.id} result={result} onChanged={refetch} />)}
    </div>
  );
}

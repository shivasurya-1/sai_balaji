"use client";

// Review settings (Admin only): when probation reviews open and how often reminders go out, and the questionnaires.

import Link from "next/link";
import { useState } from "react";
import QuestionnaireEditor from "@/components/reviews/QuestionnaireEditor";
import ReviewTimingsCard from "@/components/reviews/ReviewTimingsCard";
import { REVIEW_CSS } from "@/components/reviews/reviewStyles";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";
import { useQuestionnaires } from "@/hooks/useReviewCases";
import { retireQuestionnaire } from "@/hooks/useReviewCycles";
import { parseApiError } from "@/lib/apiError";
import type { QuestionnaireOption } from "@/types/reviewCase";

export default function ReviewSettingsPage() {
  const t = useT();
  const { data, loading, refetch } = useQuestionnaires(true);
  const [editing, setEditing] = useState<QuestionnaireOption | "new" | null>(null);
  const [problem, setProblem] = useState("");

  async function retire(item: QuestionnaireOption) {
    setProblem("");
    try {
      await retireQuestionnaire(item.id);
      refetch();
    } catch (err) {
      setProblem(parseApiError(err, t("The questionnaire could not be retired.")).message);
    }
  }

  return (
    <div>
      <style>{REVIEW_CSS}</style>
      <div className="page-header">
        <PageTitle icon="reviews" title={t("Review settings")} sub={t("Timings for the automatic steps, and the questionnaires you can attach when asking for input.")} />
        <div className="page-actions"><Link href="/dashboard/reviews" className="btn btn-ghost"><i className="ti ti-arrow-left" aria-hidden="true" /> {t("Reviews")}</Link></div>
      </div>
      <ReviewTimingsCard />
      <section className="rv-card" aria-labelledby="rs-q-title">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
          <h2 className="rv-card-title" id="rs-q-title"><i className="ti ti-list-check" aria-hidden="true" /> {t("Questionnaires")}</h2>
          <button type="button" className="btn btn-filled btn-sm" onClick={() => setEditing("new")}><i className="ti ti-plus" aria-hidden="true" /> {t("New questionnaire")}</button>
        </div>
        <p className="rv-card-sub">{t("Retiring one keeps it on the reviews that already used it.")}</p>
        {loading && !data && <p className="rv-muted">{t("Loading…")}</p>}
        {data && data.results.length === 0 && <p className="rv-muted">{t("No questionnaires yet.")}</p>}
        {(data?.results ?? []).map(item => (
          <div key={item.id} className="rv-task" style={{ cursor: "default" }}>
            <span style={{ flex: 1, minWidth: 0 }}>
              <span style={{ display: "block", fontWeight: 700, fontSize: 13.5, color: "var(--ink)" }}>{item.name}</span>
              <span className="rv-muted">{t("{n} questions", { n: item.question_count })}{item.description ? ` · ${item.description}` : ""}</span>
            </span>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditing(item)}><i className="ti ti-pencil" aria-hidden="true" /> {t("Edit")}</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => retire(item)}><i className="ti ti-archive" aria-hidden="true" /> {t("Retire")}</button>
          </div>
        ))}
        {problem && <div className="alert alert-error" style={{ marginTop: 10 }}>{problem}</div>}
      </section>
      {editing && <QuestionnaireEditor existing={editing === "new" ? null : editing} onClose={() => setEditing(null)}
        onSaved={() => { setEditing(null); refetch(); }} />}
    </div>
  );
}

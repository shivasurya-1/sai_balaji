"use client";

// The one page where a review happens. Admin sees the whole review; anyone asked for input sees their part.

import AdminCaseView from "@/components/reviews/AdminCaseView";
import CaseHeaderCard from "@/components/reviews/CaseHeaderCard";
import ParticipantCaseView from "@/components/reviews/ParticipantCaseView";
import ResultCard from "@/components/reviews/ResultCard";
import { REVIEW_CSS } from "@/components/reviews/reviewStyles";
import PageTitle from "@/components/shared/PageTitle";
import { useT } from "@/hooks/useI18n";
import { useReviewCase } from "@/hooks/useReviewCases";

export default function ReviewCasePage({ caseId }: { caseId: string }) {
  const t = useT();
  const { data: detail, loading, error, refetch } = useReviewCase(caseId);

  return (
    <div>
      <style>{REVIEW_CSS}</style>
      <div className="page-header">
        <PageTitle icon="reviews" title={detail && detail.viewer !== "employee" ? detail.employee.name : t("Review")}
          sub={detail?.viewer === "employee" ? t("Your review result.")
            : detail?.viewer === "participant" ? t("Your view has been asked for. Fill in the form below and send it to Admin.")
            : t("Choose whose view to ask and what they may see, then decide.")} />
      </div>
      {loading && !detail && <p className="rv-muted">{t("Loading…")}</p>}
      {error && !detail && <div className="alert alert-error">{t("This review could not be opened. It may not exist, or it was not shared with you.")}</div>}
      {detail?.viewer === "employee" && <ResultCard result={detail.result} onChanged={refetch} />}
      {detail && detail.viewer !== "employee" && (
        <>
          <CaseHeaderCard detail={detail} />
          <div style={{ marginTop: 16 }}>
            {detail.viewer === "admin"
              ? <AdminCaseView detail={detail} onChanged={refetch} />
              : <ParticipantCaseView detail={detail} onChanged={refetch} />}
          </div>
        </>
      )}
    </div>
  );
}

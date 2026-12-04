"use client";

import { useT } from "@/hooks/useI18n";

/** Title. (The page's Back is the layout's, see hooks/usePageBack.tsx.) (Creating is offered from the assessment types on the page, not from here.) */
export default function AssessmentsHeader() {
  const t = useT();
  return (
    <div className="page-header">
      <div>
        <div className="page-title">{t("Assessment Management")}</div>
        <div className="page-sub">{t("Build pre-onboarding assessments and assign them to people")}</div>
      </div>
    </div>
  );
}

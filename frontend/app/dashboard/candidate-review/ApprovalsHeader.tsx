"use client";

import { useT } from "@/hooks/useI18n";

interface ApprovalsHeaderProps {
  onRefresh: () => void
  isLoading: boolean
}

/** Title and a refresh. (The page's Back is the layout's, see hooks/usePageBack.tsx.) */
export default function ApprovalsHeader({ onRefresh, isLoading }: ApprovalsHeaderProps) {
  const t = useT();
  return (
    <div className="page-header">
      <div>
        <div className="page-title">{t("Onboarding Approvals")}</div>
        <div className="page-sub">{t("Review and approve employee onboarding submissions")}</div>
      </div>
      <div className="page-actions">
        <button type="button" className="btn btn-ghost" onClick={onRefresh} disabled={isLoading} suppressHydrationWarning>
          <i className={`ti ti-refresh${isLoading ? " spin" : ""}`} /> {t("Refresh")}
        </button>
      </div>
    </div>
  );
}

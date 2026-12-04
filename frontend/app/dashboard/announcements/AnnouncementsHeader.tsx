"use client";

import { useT } from "@/hooks/useI18n";

/** Title. (The page's Back is the layout's, see hooks/usePageBack.tsx.) (Posting is offered from the empty-state card, not from here.) */
export default function AnnouncementsHeader() {
  const t = useT();
  return (
    <div className="page-header">
      <div>
        <div className="page-title">{t("Announcements")}</div>
        <div className="page-sub">{t("Company-wide news, policy updates, and celebrations")}</div>
      </div>
    </div>
  )
}

"use client";

import { usePathname, useRouter } from "next/navigation";
import BackButton from "@/components/shared/BackButton";
import { usePageBackOverride } from "@/hooks/usePageBack";
import { useT } from "@/hooks/useI18n";
import { backFallbackPath, shouldShowBackButton } from "@/lib/pageBack";

/**
 * The page's Back button, drawn by the dashboard layout at the top-left of every page, just above the title: the only one a
 * page has. By default it goes to the page you came from (or, if this page was opened directly, the page above it). A page that
 * needs another action registers it with usePageBack (hooks/usePageBack.tsx); this same button then runs it.
 */
export default function PageBackButton() {
  const t = useT();
  const router = useRouter();
  const pathname = usePathname();
  const override = usePageBackOverride();
  if (!override && !shouldShowBackButton(pathname)) return null;

  function goBack() {
    if (override) override.onBack();
    else if (window.history.length > 1) router.back();
    else router.push(backFallbackPath(pathname));
  }

  return (
    <div className="page-back-row">
      <BackButton onClick={goBack} ariaLabel={t("Go back")} />
    </div>
  );
}

"use client";

// THE Back button. Every "Back" in the app renders through this one component, so they all look and behave alike: a pill with
// the arrow in a brand-gradient circle (`.page-back` in app/aira-theme.css). Two ways it is used:
//   - leaving a page: never place it in a page yourself. The dashboard layout draws one at the top-left of every page
//     (components/dashboard/PageBackButton.tsx); a page that needs a different action (e.g. "back to the overview view")
//     registers it with usePageBack (hooks/usePageBack.tsx) and the same button runs it;
//   - stepping back inside a wizard or a dialog, next to its "Next": place it there with onClick.

import { useT } from "@/hooks/useI18n";

interface BackButtonProps {
  onClick: () => void;
  /** Accessible name when it should differ from the visible "Back" (the page-level one is "Go back"). */
  ariaLabel?: string;
  disabled?: boolean;
}

export default function BackButton({ onClick, ariaLabel, disabled = false }: BackButtonProps) {
  const t = useT();
  return (
    <button type="button" className="page-back" onClick={onClick} aria-label={ariaLabel} disabled={disabled}>
      <span className="page-back-arrow" aria-hidden="true"><i className="ti ti-arrow-left" /></span>
      {t("Back")}
    </button>
  );
}

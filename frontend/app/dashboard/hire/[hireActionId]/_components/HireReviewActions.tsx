"use client";

// The footer buttons of the Review step: Back, and the Hire button at the bottom right, always in view.

import BackButton from "@/components/shared/BackButton";
import { useT } from "@/hooks/useI18n";

interface Props {
  isHiring: boolean;
  /** Empty when the person can be hired (the labels of the problems listed on the Review step). */
  blockingReasons: string[];
  onBack: () => void;
  onHire: () => void;
}

export default function HireReviewActions({ isHiring, blockingReasons, onBack, onHire }: Props) {
  const t = useT();
  const isBlocked = blockingReasons.length > 0;
  return (
    <>
      {isBlocked && (
        <span id="hire-blocked-note" className="hw-blocked">
          <i className="ti ti-alert-circle" aria-hidden="true" /> {blockingReasons.length === 1 ? t("1 item to complete") : t("{count} items to complete", { count: blockingReasons.length })}
        </span>
      )}
      <BackButton onClick={onBack} disabled={isHiring} />
      <button type="button" className="hw-hire" onClick={onHire} disabled={isHiring || isBlocked} aria-busy={isHiring}
        aria-describedby={isBlocked ? "hire-blocked-note" : undefined}
        title={isBlocked ? t("Complete these first: {reasons}", { reasons: blockingReasons.join(", ") }) : undefined}>
        <i className={`ti ${isHiring ? "ti-loader-2 spin" : "ti-user-check"}`} aria-hidden="true" />
        {isHiring ? t("Hiring…") : t("Hire employee")}
      </button>
    </>
  );
}

"use client";

// The cookie notice at the bottom of every page (sign-in included) until the person presses "Got it". The choice is remembered in
// this browser only. It is a notice, not a consent gate: Sai Balaji HRMS sets only strictly necessary sign-in cookies (/cookie-policy).

import Link from "next/link";
import { useEffect, useState } from "react";
import { useT } from "@/hooks/useI18n";
import { LEGAL_LINKS } from "@/lib/brand";

const SEEN_KEY = "sbhrms_cookie_notice_seen";
const LEGACY_SEEN_KEY = "aira_cookie_notice_seen";
const POLICY_PLACEHOLDER = "{policy}";

function hasSeenNotice(): boolean {
  try {
    return (
      window.localStorage.getItem(SEEN_KEY) === "1"
      || window.localStorage.getItem(LEGACY_SEEN_KEY) === "1"
    );
  } catch {
    return false;   // storage blocked (private window): show the notice, it simply comes back next time
  }
}

export default function CookieNotice() {
  const t = useT();
  const [isVisible, setIsVisible] = useState(false);
  useEffect(() => { setIsVisible(!hasSeenNotice()); }, []);

  function dismiss() {
    setIsVisible(false);
    try {
      window.localStorage.setItem(SEEN_KEY, "1");
      window.localStorage.removeItem(LEGACY_SEEN_KEY);
    } catch { /* not remembered; the notice returns next visit */ }
  }

  if (!isVisible) return null;
  const [before, after = ""] = t("We use cookies to ensure you get the best experience. Check our {policy}.").split(POLICY_PLACEHOLDER);
  return (
    <div className="cookie-notice" role="region" aria-label={t("Cookie notice")}>
      <i className="ti ti-cookie" aria-hidden="true" />
      <p>
        {before}
        <Link href={LEGAL_LINKS.cookies}>{t("cookie policy")}</Link>
        {after}
      </p>
      <button type="button" className="rvbtn pri" onClick={dismiss}>{t("Got it")}</button>
    </div>
  );
}

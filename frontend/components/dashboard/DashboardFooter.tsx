"use client";

import Link from "next/link";
import { useT } from "@/hooks/useI18n";
import { LEGAL_LINKS, PRODUCT, VENDOR } from "@/lib/brand";

// Global footer on every dashboard page: Sai Balaji HRMS brand & copyright on the left,
// and in-app legal & security policy pages on the right.

const IS_DEMO_BUILD = process.env.NEXT_PUBLIC_DEMO_BUILD === "true";

export default function DashboardFooter() {
  const t = useT();
  const year = new Date().getFullYear();
  return (
    <footer className="site-footer">
      <div className="footer-inner">
        <div className="footer-brand">
          <span className="footer-logo" aria-hidden="true">
            <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.2}>
              <path d="M12 3 21 8v8l-9 5-9-5V8z" />
            </svg>
          </span>
          <b>{PRODUCT.name}</b>
          <span className="footer-copy">
            {IS_DEMO_BUILD ? `${t("Interactive demo")} · ` : ""}
            {t("© {year} {company}. All rights reserved.", { year, company: VENDOR.name })}
          </span>
        </div>

        <nav className="footer-links" aria-label={t("Legal")}>
          <Link href={LEGAL_LINKS.terms}>{t("Terms & Conditions")}</Link>
          <Link href={LEGAL_LINKS.privacy}>{t("Privacy Policy")}</Link>
          <Link href={LEGAL_LINKS.cookies}>{t("Cookie Policy")}</Link>
          <Link href={LEGAL_LINKS.security}>{t("Security Policy")}</Link>
        </nav>
      </div>
    </footer>
  );
}

import type { ReactNode } from "react";
import Link from "next/link";
import { LEGAL_LINKS, PRODUCT } from "@/lib/brand";

type LegalPageId = "terms" | "privacy" | "cookies" | "security";

const NAV_ITEMS: { id: LegalPageId; label: string; href: string }[] = [
  { id: "terms", label: "Terms & Conditions", href: LEGAL_LINKS.terms },
  { id: "privacy", label: "Privacy Policy", href: LEGAL_LINKS.privacy },
  { id: "cookies", label: "Cookie Policy", href: LEGAL_LINKS.cookies },
  { id: "security", label: "Security Policy", href: LEGAL_LINKS.security },
];

interface LegalPageShellProps {
  active: LegalPageId;
  title: string;
  subtitle: string;
  effectiveDate?: string;
  documentCode?: string;
  children: ReactNode;
}

/** Shared public shell for Sai Balaji HRMS legal & security policy pages (accessible signed in or signed out). */
export default function LegalPageShell({
  active,
  title,
  subtitle,
  effectiveDate = "December 2026",
  documentCode,
  children,
}: LegalPageShellProps) {
  const year = new Date().getFullYear();

  return (
    <main className="cookie-policy">
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 14,
          paddingBottom: 16,
          marginBottom: 28,
          borderBottom: "1px solid var(--line)",
        }}
      >
        <Link
          href="/dashboard"
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 9,
            textDecoration: "none",
            color: "var(--ink)",
            fontWeight: 800,
            fontSize: 15,
          }}
        >
          <span className="footer-logo" aria-hidden="true">
            <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.2}>
              <path d="M12 3 21 8v8l-9 5-9-5V8z" />
            </svg>
          </span>
          <span>{PRODUCT.name}</span>
        </Link>

        <nav aria-label="Legal policies" style={{ display: "flex", gap: 16, flexWrap: "wrap", alignItems: "center" }}>
          {NAV_ITEMS.map(item => (
            <Link
              key={item.id}
              href={item.href}
              aria-current={item.id === active ? "page" : undefined}
              style={{
                fontSize: 13,
                fontWeight: item.id === active ? 700 : 500,
                color: item.id === active ? "var(--brand)" : "var(--muted)",
                textDecoration: item.id === active ? "underline" : "none",
                textUnderlineOffset: 4,
              }}
            >
              {item.label}
            </Link>
          ))}
        </nav>
      </header>

      <div style={{ marginBottom: 24 }}>
        <h1 style={{ letterSpacing: "-0.015em" }}>{title}</h1>
        <p className="lede" style={{ marginTop: 8, marginBottom: 14, fontSize: 15, lineHeight: 1.55 }}>
          {subtitle}
        </p>
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: "6px 18px",
            padding: "10px 14px",
            borderRadius: 10,
            background: "var(--surface)",
            border: "1px solid var(--line)",
            fontSize: 12,
            color: "var(--muted)",
          }}
        >
          <span><strong style={{ color: "var(--ink)" }}>Effective Date:</strong> {effectiveDate}</span>
          <span><strong style={{ color: "var(--ink)" }}>Platform:</strong> {PRODUCT.name}</span>
          <span><strong style={{ color: "var(--ink)" }}>Jurisdiction:</strong> India</span>
          {documentCode && <span><strong style={{ color: "var(--ink)" }}>Ref:</strong> {documentCode}</span>}
        </div>
      </div>

      <article style={{ display: "flex", flexDirection: "column", gap: 4 }}>
        {children}
      </article>

      <footer
        style={{
          marginTop: 44,
          paddingTop: 18,
          borderTop: "1px solid var(--line)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
          fontSize: 12.5,
          color: "var(--muted)",
        }}
      >
        <span>{`© ${year} ${PRODUCT.name}. All rights reserved.`}</span>
        <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
          <Link href="/dashboard">{`Back to ${PRODUCT.name}`}</Link>
          <Link href="/login">Sign in</Link>
        </div>
      </footer>
    </main>
  );
}

import type { Metadata } from "next";
import Link from "next/link";
import LegalPageShell from "@/components/LegalPageShell";
import { LEGAL_LINKS, PRODUCT } from "@/lib/brand";

// Public Cookie Policy for Sai Balaji HRMS (accessible signed in or signed out; see proxy.ts).
// Must stay in exact sync with backend/apps/accounts/services_session.py and frontend/lib/auth.ts.

export const metadata: Metadata = { title: `Cookie Policy · ${PRODUCT.name}` };

interface StoredItem {
  name: string;
  flags: string;
  purpose: string;
  lasts: string;
}

const COOKIES: StoredItem[] = [
  {
    name: "sbhrms_access_token",
    flags: "HttpOnly · Secure · SameSite=Lax",
    purpose: "Cryptographically signed JWT session credential used to authenticate API and WebSocket requests. Strictly inaccessible to client-side JavaScript.",
    lasts: "15 minutes (automatically renewed while your session remains active)",
  },
  {
    name: "sbhrms_refresh_token",
    flags: "HttpOnly · Secure · SameSite=Lax",
    purpose: "Silently rotates your short-lived access token without requiring re-entry of your password. Rotated on every use with immediate server-side blacklisting of prior tokens.",
    lasts: "7 days (revoked immediately upon sign-out or password change)",
  },
  {
    name: "sbhrms_auth",
    flags: "Secure (HTTPS) · SameSite=Lax",
    purpose: "Lightweight first-party session indicator evaluated together with your signed HttpOnly token cookie for page routing.",
    lasts: "8 hours",
  },
  {
    name: "sbhrms_user",
    flags: "Secure (HTTPS) · SameSite=Lax",
    purpose: "Stores non-sensitive display metadata (name, designation, and menu labels) to render the workspace shell cleanly prior to API hydration. Never trusted for authorization — all permissions are verified server-side from your signed HttpOnly token.",
    lasts: "8 hours",
  },
];

const BROWSER_STORAGE: { name: string; storage: string; purpose: string; lasts: string }[] = [
  {
    name: "Theme & language preferences",
    storage: "localStorage",
    purpose: "Retains your selected visual theme (light/dark/accent) and preferred display language on this device.",
    lasts: "Until changed or browser site data is cleared",
  },
  {
    name: "Cookie notice & workspace layout",
    storage: "localStorage",
    purpose: "Remembers acknowledgement of the cookie notice, Approvals view preference (cards/list), Settings layout preferences, and voice assistant mute state.",
    lasts: "Until browser site data is cleared",
  },
  {
    name: "Multi-tab session refresh coordination",
    storage: "localStorage",
    purpose: "Stores a numeric timestamp only (zero tokens or personal data) so multiple open browser tabs do not trigger simultaneous refresh rotations.",
    lasts: "Overwritten on each silent token refresh",
  },
  {
    name: "Announcement read state",
    storage: "localStorage",
    purpose: "Records which internal company announcements have already been opened in this browser to prevent duplicate view counts.",
    lasts: "Until browser site data is cleared",
  },
];

export default function CookiePolicyPage() {
  const product = PRODUCT.name;

  return (
    <LegalPageShell
      active="cookies"
      title="Cookie Policy"
      subtitle={`Transparent disclosure of every first-party cookie and browser storage entry used by ${product}, its security attributes, and retention duration.`}
      documentCode="SBHRMS-CP-2026"
    >
      <h2>1. Strictly Necessary First-Party Cookies Only</h2>
      <p>
        {`${product} deploys a minimal set of first-party, strictly necessary cookies required solely for secure authentication, session continuity, and cross-site request protection. This platform does `}
        <strong>not</strong>
        {" deploy advertising, marketing, behavioral analytics, cross-site profiling, or third-party tracking cookies, and never shares cookie data with external entities."}
      </p>

      <table className="cookie-table">
        <caption>{`First-party cookies set by ${product}`}</caption>
        <thead>
          <tr>
            <th scope="col">Cookie Name</th>
            <th scope="col">Security Attributes</th>
            <th scope="col">Lawful &amp; Technical Purpose</th>
            <th scope="col">Retention Period</th>
          </tr>
        </thead>
        <tbody>
          {COOKIES.map(item => (
            <tr key={item.name}>
              <td><code>{item.name}</code></td>
              <td style={{ whiteSpace: "nowrap", fontSize: 12 }}>{item.flags}</td>
              <td>{item.purpose}</td>
              <td>{item.lasts}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p style={{ fontSize: 12.5, color: "var(--muted)", marginTop: 8 }}>
        Migration notice: Any legacy cookies remaining from prior software versions are automatically expired and removed upon your
        next sign-in, token refresh, or sign-out.
      </p>

      <h2>2. Local Browser Storage (Non-Cookie Device Preferences)</h2>
      <p>
        A small set of non-sensitive interface preferences is saved in your browser&apos;s local storage so workspace settings persist
        across visits. These entries remain strictly on your device, are never transmitted to third parties, and never contain
        passwords, JWT credentials, or statutory personal identifiers.
      </p>

      <table className="cookie-table">
        <caption>Local browser storage entries</caption>
        <thead>
          <tr>
            <th scope="col">Category</th>
            <th scope="col">Mechanism</th>
            <th scope="col">Purpose</th>
            <th scope="col">Retention Period</th>
          </tr>
        </thead>
        <tbody>
          {BROWSER_STORAGE.map(item => (
            <tr key={item.name}>
              <td><strong>{item.name}</strong></td>
              <td><code>{item.storage}</code></td>
              <td>{item.purpose}</td>
              <td>{item.lasts}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2>3. Cookie Security &amp; Anti-CSRF Safeguards</h2>
      <p>
        {"Authentication credentials are stored exclusively inside "}
        <code>HttpOnly</code>
        {" cookies (unreachable by JavaScript to defend against XSS token theft), enforced over HTTPS in production via the "}
        <code>Secure</code>
        {" attribute, bounded with "}
        <code>SameSite=Lax</code>
        {", and reinforced on the server by strict "}
        <code>Origin</code>
        {" and "}
        <code>Sec-Fetch-Site</code>
        {" verification on every state-changing API call. Additional safeguards are detailed in our "}
        <Link href={LEGAL_LINKS.security}>Security Policy</Link>.
      </p>

      <h2>4. Managing or Clearing Browser Cookies</h2>
      <p>
        {`Because the cookies enumerated in Section 1 are strictly necessary to establish and protect an authenticated session, blocking them in browser settings will prevent sign-in to ${product}. You may delete all cookies and site data at any time through your browser settings, which will immediately terminate your active session. For broader data protection rights, review our `}
        <Link href={LEGAL_LINKS.privacy}>Privacy Policy</Link>
        {" and "}
        <Link href={LEGAL_LINKS.terms}>Terms &amp; Conditions</Link>
        {", or contact your HR department."}
      </p>
    </LegalPageShell>
  );
}

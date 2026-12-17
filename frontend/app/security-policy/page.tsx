import type { Metadata } from "next";
import Link from "next/link";
import LegalPageShell from "@/components/LegalPageShell";
import { LEGAL_LINKS, PRODUCT } from "@/lib/brand";

export const metadata: Metadata = { title: `Security Policy · ${PRODUCT.name}` };

const LIST_STYLE = {
  paddingLeft: 22,
  margin: "4px 0 16px",
  fontSize: 14,
  lineHeight: 1.7,
  display: "grid",
  gap: 6,
} as const;

const CONTROLS = [
  ["Password Complexity & Account Lockout", "Server-enforced password validation (minimum length, non-common, non-numeric, similarity checks) paired with automatic 30-minute account lockout after 5 consecutive failed sign-in attempts."],
  ["OTP & One-Time Link Controls", "Email verification codes expire after 10 minutes with a hard 5-attempt cap and a 60-second resend cooldown. Onboarding invitation links are strictly single-use and expire after 72 hours."],
  ["Hardened Session Lifecycle", "Access tokens (15 minutes) and refresh tokens (7 days) are issued strictly in HttpOnly, Secure (HTTPS), SameSite=Lax cookies (`sbhrms_access_token`, `sbhrms_refresh_token`). Refresh tokens rotate on every use with immediate server-side blacklisting; sign-out and password changes invalidate prior sessions."],
  ["Application-Layer Field Encryption", "Highly sensitive PII — bank account numbers, IFSC codes, PAN, UAN, Aadhaar-registered names, and onboarding drafts holding them — is encrypted using authenticated Fernet encryption (AES-128-CBC + HMAC-SHA256) prior to database write, with separate HMAC-SHA256 blind indexes for secure lookups."],
  ["Transport & Browser Defense Wall", "Production enforces HTTPS/TLS with HSTS (1 year, includeSubDomains, preload), Content-Security-Policy (blocking frame-ancestors, object plugins, and base-tag hijacking), X-Frame-Options: DENY, X-Content-Type-Options: nosniff, Referrer-Policy, Permissions-Policy, Cross-Origin-Opener-Policy, and Cache-Control: no-store on API payloads."],
  ["Cross-Site (CSRF / Origin) Wall", "Every state-changing cookie-authenticated API call (POST, PUT, PATCH, DELETE) is validated against SameSite=Lax, Sec-Fetch-Site headers, and an explicit trusted Origin allowlist on the server; cross-site mutations are rejected with HTTP 403."],
  ["Server-Side RBAC & Segregation of Duties", "Every API endpoint enforces authenticated identity, granular permission codenames, and branch/region/team data scope server-side. Segregation-of-duties rules strictly block self-approval on leave, expense, loan/advance, separation, and personnel action workflows."],
  ["File Upload & XSS Defenses", "Uploaded files undergo magic-byte content signature inspection (never trusting client MIME headers alone) and strict file-size caps. In-browser HTML and spreadsheet previews are sanitized via DOMPurify prior to rendering."],
  ["Rate Limiting & Device Authentication", "Dedicated per-endpoint rate throttles guard login, token refresh, password reset, OTP verification, invite resends, and external APIs. Biometric device ingestion uses constant-time cryptographic token comparison (`hmac.compare_digest`) and payload batch limits."],
  ["Immutable Audit Logging", "Material authentication, approval, payroll, statutory configuration, loan, and administrative events are recorded in an append-only Audit Log capturing actor identity, timestamp, branch, change summary, and source IP address."],
] as const;

export default function SecurityPolicyPage() {
  const product = PRODUCT.name;

  return (
    <LegalPageShell
      active="security"
      title="Security Policy"
      subtitle={`Multi-layered technical, cryptographic, and administrative controls protecting employee, attendance, and payroll data in ${product}.`}
      documentCode="SBHRMS-SP-2026"
    >
      <h2>1. Security Governance &amp; Defense-in-Depth Architecture</h2>
      <p>
        {`${product} is engineered on a defense-in-depth security model designed to align with reasonable security practices and procedures under Section 43A of the Information Technology Act, 2000 and the Digital Personal Data Protection Act, 2023. Security is enforced across independent, overlapping layers — transport, browser headers, origin validation, authentication, server-side authorization, application-layer encryption, input/file validation, and immutable auditing — so no single control acts as a sole point of defense.`}
      </p>

      <h2>2. Enforced Technical &amp; Administrative Safeguards</h2>
      <table className="cookie-table">
        <caption>{`Active security controls enforced across ${product}`}</caption>
        <thead>
          <tr>
            <th scope="col">Control Domain</th>
            <th scope="col">Enforced Technical Safeguard</th>
          </tr>
        </thead>
        <tbody>
          {CONTROLS.map(([layer, detail]) => (
            <tr key={layer}>
              <td style={{ whiteSpace: "nowrap" }}><strong>{layer}</strong></td>
              <td>{detail}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2>3. Segregation of Duties &amp; Principle of Least Privilege</h2>
      <p>
        Administrative, HR, payroll, and managerial access is granted strictly according to job responsibility. Server-side guards
        enforce branch and regional boundaries so branch-level administrators cannot access records of other locations, while
        mandatory segregation-of-duties checks prohibit any individual from self-approving financial, leave, loan, or employment
        actions.
      </p>

      <h2>4. Mandatory User Security Obligations</h2>
      <p>
        Strong technical controls depend on responsible use by every Authorized User:
      </p>
      <ul style={LIST_STYLE}>
        <li>Access the platform exclusively via official HTTPS URLs and verify the browser address bar before entering credentials.</li>
        <li>Never share passwords, OTP codes, or single-use onboarding links — HR and IT administrators will never request your password.</li>
        <li>Sign out immediately when leaving a shared terminal and store downloaded statutory documents (payslips, Form 16, reports) securely in accordance with company confidentiality rules.</li>
      </ul>

      <h2>5. Security Incident Reporting &amp; Response Protocol</h2>
      <p>
        If you observe unauthorized account access, suspicious email links, unexpected password reset notices, or a potential data
        exposure or software vulnerability, do not click unverified links or forward sensitive screenshots over unapproved channels.
        Immediately change your password (which revokes active sessions) and escalate the incident to the HR Department and System
        Administrator via <strong>HR Help</strong> so audit logs can be preserved and remedial action initiated promptly.
      </p>

      <h2>6. Policy Scope &amp; Operational Notice</h2>
      <p>
        {`This Security Policy accurately documents the technical and procedural safeguards actively implemented within ${product}. It serves as an operational governance statement and does not constitute an external third-party compliance certification or absolute warranty against unprecedented cyber threats. Read this policy together with our `}
        <Link href={LEGAL_LINKS.terms}>Terms &amp; Conditions</Link>
        {", "}
        <Link href={LEGAL_LINKS.privacy}>Privacy Policy</Link>
        {", and "}
        <Link href={LEGAL_LINKS.cookies}>Cookie Policy</Link>.
      </p>
    </LegalPageShell>
  );
}

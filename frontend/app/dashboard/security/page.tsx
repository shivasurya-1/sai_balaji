import InfoPage, { type InfoSection } from "@/components/dashboard/InfoPage";
import { PRODUCT } from "@/lib/brand";

// How Sai Balaji HRMS protects sign-in, transport, and data. Every number and safeguard reflects active backend & frontend code.
const SECTIONS: InfoSection[] = [
  {
    icon: "ti-key", title: "Signing in",
    points: [
      "Passwords must meet strength rules: minimum length, not a common password, not only numbers, and not too similar to your name or email.",
      "After 5 wrong passwords your account is locked for 30 minutes.",
      "Codes sent by email (for example to reset a password) work for 10 minutes, allow 5 tries, and a new one can be asked for after 1 minute.",
      "The link in an onboarding invitation works once, for 72 hours. If it expires, HR can send a new one, and the old link stops working.",
    ],
  },
  {
    icon: "ti-device-laptop", title: "Your session & cookies",
    points: [
      "Your sign-in tokens are kept in HttpOnly, Secure (HTTPS), SameSite=Lax cookies (`sbhrms_access_token` and `sbhrms_refresh_token`) that page scripts cannot read.",
      "You stay signed in for up to 7 days with rotating refresh tokens that are immediately blacklisted on use. The short-lived access token lasts 15 minutes and renews automatically.",
      "Sign out on a shared computer. Signing out or changing your password immediately revokes your session.",
    ],
  },
  {
    icon: "ti-shield-lock", title: "Data security wall & access control",
    points: [
      "Every action is checked on the server against your role, permissions, and branch/region scope — never only on the screen.",
      "Sensitive PII (PAN, Aadhaar-registered name, UAN, bank account number, IFSC) is encrypted with Fernet at the application layer before database storage.",
      "State-changing API requests verify trusted Origins and Sec-Fetch-Site headers; API responses disable browser/proxy caching (no-store) and enforce strict CSP, X-Frame-Options, and nosniff headers.",
      "Uploaded files are checked by actual file signature bytes, and you cannot approve your own leave, expense, or loan requests.",
    ],
  },
  {
    icon: "ti-history", title: "Records and audit",
    points: [
      "Important actions (sign-ins, approvals, payroll runs, salary/statutory edits, loans, and Settings changes) are recorded with who did them, when, and from which IP.",
      "Authorized administrators can review these immutable records in the Audit Log.",
      "Emails the system sends are logged with their delivery status.",
    ],
  },
  {
    icon: "ti-alert-triangle", title: "If something looks wrong",
    points: [
      "If you did not request a password reset or invitation email, do not click the link and tell HR.",
      "If you think someone used your account, change your password and raise an HR help request straight away.",
    ],
  },
];

export default function SecurityPage() {
  return (
    <InfoPage
      icon="ti-info-circle"
      title="Security"
      subtitle={`How ${PRODUCT.name} protects your sign-in, sessions, and sensitive HR & payroll data.`}
      sections={SECTIONS}
      footnote="This page describes how the system works. It is not a certification or a guarantee. To report a concern, contact HR."
    />
  );
}

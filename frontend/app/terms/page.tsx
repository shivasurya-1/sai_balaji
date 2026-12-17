import type { Metadata } from "next";
import Link from "next/link";
import LegalPageShell from "@/components/LegalPageShell";
import { LEGAL_LINKS, PRODUCT } from "@/lib/brand";

export const metadata: Metadata = { title: `Terms & Conditions · ${PRODUCT.name}` };

const LIST_STYLE = {
  paddingLeft: 22,
  margin: "4px 0 16px",
  fontSize: 14,
  lineHeight: 1.7,
  display: "grid",
  gap: 6,
} as const;

export default function TermsPage() {
  const product = PRODUCT.name;

  return (
    <LegalPageShell
      active="terms"
      title="Terms & Conditions"
      subtitle={`Governing authorized access, acceptable workplace use, confidentiality, and statutory compliance on ${product}.`}
      documentCode="SBHRMS-TC-2026"
    >
      <h2>1. Acceptance, Scope &amp; Authorized Access</h2>
      <p>
        {`${product} is a private, enterprise human resources, attendance, leave, statutory compliance, and payroll management platform operated solely for authorized employees, officers, managers, HR personnel, payroll administrators, and designated representatives of the Organization ("Authorized Users").`}
      </p>
      <p>
        {`By accessing, signing in to, or using ${product}, you acknowledge that you have read, understood, and agreed to be legally bound by these Terms & Conditions, together with the Organization's internal HR, IT, and Information Security policies. Unauthorized access or use is strictly prohibited and may result in disciplinary action and civil or criminal liability under applicable Indian law, including the Information Technology Act, 2000.`}
      </p>

      <h2>2. Account Security, Credentials &amp; Non-Transferability</h2>
      <p>
        Access accounts, passwords, email one-time passcodes (OTPs), and single-use onboarding or password-reset links are issued to
        individuals and are strictly personal and non-transferable. Every Authorized User must:
      </p>
      <ul style={LIST_STYLE}>
        <li>Maintain a strong, unique password complying with platform complexity rules and never disclose credentials to any colleague, supervisor, or third party.</li>
        <li>Refrain from logging in on behalf of another user or permitting any third party to act under their session or identity.</li>
        <li>Sign out immediately after using any shared, public, or kiosk workstation and lock unattended devices.</li>
        <li>Report any suspected credential compromise, unauthorized session activity, or unexpected reset/invitation email to HR or the System Administrator without delay.</li>
      </ul>

      <h2>3. Permitted Use &amp; Strictly Prohibited Conduct</h2>
      <p>
        {`Authorized Users may use ${product} exclusively for bona fide employment, HR administration, attendance, leave, and payroll purposes within the scope of their assigned role. Users shall not, directly or indirectly:`}
      </p>
      <ul style={LIST_STYLE}>
        <li>Access, view, query, download, or modify records belonging to employees, branches, regions, or payroll cycles outside their explicitly granted role and data scope.</li>
        <li>Attempt to bypass authentication controls, session expirations, rate limits, origin/CSRF protections, biometric or geofenced attendance validations, or approval workflows (including self-approval prohibitions).</li>
        <li>Submit falsified, misleading, or unauthorized attendance regularizations, leave requests, expense claims, tax declarations, loan/advance applications, or identity documents.</li>
        <li>Upload malware, executable payloads disguised under alternate extensions, scripts, or content intended to compromise platform integrity or other users.</li>
        <li>Probe, scan, scrape, reverse-engineer, stress-test, or interfere with the operation, APIs, or security controls of the platform without prior written authorization from the Organization.</li>
      </ul>

      <h2>4. Confidentiality &amp; Protection of Sensitive HR Data</h2>
      <p>
        {`All personal, employment, compensation, banking, and statutory records accessible through ${product} — including salary structures, CTC breakdowns, payslips, Form 16, tax declarations, PAN, Aadhaar-registered names, UAN, ESIC numbers, bank account numbers, IFSC codes, loan ledgers, and performance records — constitute strictly confidential information of the Organization.`}
      </p>
      <p>
        Users granted managerial, HR, payroll, or administrative privileges must treat all such information on a strict need-to-know
        basis, must not export, screenshot, forward, or store records on unauthorized personal devices or channels, and remain bound
        by these confidentiality obligations even after role reassignment or separation from employment.
      </p>

      <h2>5. Accuracy of Submissions &amp; Statutory Payroll Governance</h2>
      <p>
        Each employee warrants that all onboarding data, statutory identification numbers, bank account particulars, attendance
        corrections, leave requests, expense bills, investment declarations, and loan/advance requests submitted via the platform are
        complete, accurate, and genuine.
      </p>
      <p>
        Salary computation, loss-of-pay adjustments, loan recoveries, and statutory deductions or contributions (including EPF, EPS,
        EDLI, ESIC, Professional Tax, Labour Welfare Fund, and Income Tax / TDS) remain governed by prevailing Indian labour, social
        security, and taxation statutes, as well as final review and approval by authorized HR and payroll officers.
      </p>

      <h2>6. Audit Trail, Compliance Monitoring &amp; Evidentiary Integrity</h2>
      <p>
        {`To safeguard data integrity and support statutory compliance, ${product} automatically records material user and administrative actions — including sign-ins, failed authentication attempts, approvals, rejections, employee record modifications, payroll runs, statutory configuration edits, loan actions, and document downloads — in an append-only Audit Log capturing actor identity, timestamp, branch, and IP address. Users consent to such compliance logging as a condition of platform access.`}
      </p>

      <h2>7. Intellectual Property &amp; Data Ownership</h2>
      <p>
        {`All software architecture, source code, interfaces, workflows, and documentation comprising ${product} remain protected intellectual property. All employment, attendance, compliance, and payroll data entered into or generated within the workspace remain the exclusive property of the Organization.`}
      </p>

      <h2>8. Suspension, Revocation &amp; Post-Termination Retention</h2>
      <p>
        {`The Organization reserves the right to restrict, suspend, or revoke any user's access to ${product} immediately upon separation from employment, role transfer, security investigation, or suspected violation of these Terms. Revocation of login access does not affect statutory retention of employment, tax, provident fund, and audit records as detailed in our `}
        <Link href={LEGAL_LINKS.privacy}>Privacy Policy</Link>.
      </p>

      <h2>9. Disclaimers, Limitation of Liability &amp; Force Majeure</h2>
      <p>
        {`${product} is provided on an "as-is" and "as-available" basis for internal organizational administration. While robust technical safeguards are maintained to protect availability and accuracy, the Organization shall not be liable for temporary interruptions caused by scheduled maintenance, telecommunications failures, third-party cloud or statutory portal outages, or events beyond reasonable control (force majeure). To the fullest extent permitted under applicable Indian law, liability for indirect, incidental, or consequential damages arising from unauthorized or improper user actions is excluded.`}
      </p>

      <h2>10. Amendments, Severability, Governing Law &amp; Jurisdiction</h2>
      <p>
        These Terms &amp; Conditions may be updated periodically to reflect statutory, operational, or security changes; continued use
        of the platform following an update constitutes acceptance of the revised Terms. If any provision is held invalid or
        unenforceable by a court of competent jurisdiction, the remaining provisions shall continue in full force and effect.
      </p>
      <p>
        {"These Terms shall be read in conjunction with our "}
        <Link href={LEGAL_LINKS.privacy}>Privacy Policy</Link>
        {", "}
        <Link href={LEGAL_LINKS.cookies}>Cookie Policy</Link>
        {", and "}
        <Link href={LEGAL_LINKS.security}>Security Policy</Link>
        {". They are governed by and construed in accordance with the laws of India, and any dispute shall be subject to the exclusive jurisdiction of the competent courts where the Organization maintains its registered office."}
      </p>
    </LegalPageShell>
  );
}

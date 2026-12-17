import type { Metadata } from "next";
import Link from "next/link";
import LegalPageShell from "@/components/LegalPageShell";
import { LEGAL_LINKS, PRODUCT } from "@/lib/brand";

export const metadata: Metadata = { title: `Privacy Policy · ${PRODUCT.name}` };

const LIST_STYLE = {
  paddingLeft: 22,
  margin: "4px 0 16px",
  fontSize: 14,
  lineHeight: 1.7,
  display: "grid",
  gap: 6,
} as const;

const RETENTION_ROWS = [
  ["Employee & statutory payroll records (post-exit)", "8 years from separation", "Retained to satisfy statutory audit and record-keeping obligations under the Income-tax Act, 1961, EPF & MP Act, 1952, ESI Act, 1948, and applicable labour laws. Statutory records cannot be deleted early."],
  ["Deactivated employee profiles", "Compliance retention window", "Marked inactive rather than hard-deleted so historical payslips, statutory filings, approvals, and audit references remain intact."],
  ["Biometric device enrolments & punch logs", "1 year post-exit or device removal", "Enrolments are marked removed upon separation or device deactivation and purged automatically once the configured retention period expires."],
  ["Bulk employee import files & row errors", "30 days after import completion", "Automatically deleted by scheduled background retention tasks once import reconciliation is complete."],
  ["Non-statutory personal fields", "Until verified erasure request", "May be corrected or erased upon verified written request to HR where no statutory or legal retention obligation applies."],
  ["Audit & security event logs", "Retained for statutory & security audit", "Immutable, append-only records of sensitive actions; cannot be altered or deleted from application screens."],
] as const;

const ACCESS_ROWS = [
  ["Employee (Data Principal)", "Own profile, attendance records, leave balances, payslips/requests, tax declarations, loans/advances, and HR help tickets."],
  ["Reporting Manager", "Attendance, leave, regularization, and assigned workflow approvals strictly for direct reporting team members."],
  ["Branch / Regional HR & Admin", "Employee records and operational HR workflows strictly scoped to their assigned branch or region."],
  ["Head Office HR / Payroll Admin", "Payroll cycles, statutory filings (EPF, ESIC, PT, LWF, TDS), loans, and authorized cross-branch HR administration."],
  ["System Administrator / Management", "Organization-wide configuration, security audit logs, and executive oversight reports strictly per assigned RBAC permissions."],
] as const;

export default function PrivacyPolicyPage() {
  const product = PRODUCT.name;

  return (
    <LegalPageShell
      active="privacy"
      title="Privacy Policy"
      subtitle={`How ${product} collects, encrypts, retains, restricts, and governs employee personal and statutory data under Indian law.`}
      documentCode="SBHRMS-PP-2026"
    >
      <h2>1. Legal Framework, Role &amp; Basis of Processing</h2>
      <p>
        {`${product} processes personal and sensitive personal data strictly on behalf of the employing Organization (acting as the Data Fiduciary) for legitimate employment administration and statutory compliance. Processing is conducted in accordance with applicable Indian laws, including the Digital Personal Data Protection Act, 2023 (Section 7 legitimate uses for employment purposes), the Information Technology Act, 2000 and the Reasonable Security Practices and Procedures and Sensitive Personal Data or Information (SPDI) Rules, as well as the Income-tax Act, 1961, the Employees' Provident Funds and Miscellaneous Provisions Act, 1952, and the Employees' State Insurance Act, 1948.`}
      </p>

      <h2>2. Categories of Personal Data Processed</h2>
      <p>
        {`Only information strictly necessary for workforce management, payroll disbursement, and statutory reporting is collected and maintained within ${product}:`}
      </p>
      <ul style={LIST_STYLE}>
        <li><strong>Identity &amp; Contact Particulars:</strong> Legal name, employee code, official and personal email addresses, telephone numbers, residential address, emergency contacts, date of birth, and onboarding verification documents.</li>
        <li><strong>Encrypted Financial &amp; Statutory Identifiers:</strong> Permanent Account Number (PAN), Aadhaar-registered name, Universal Account Number (UAN), ESIC number, bank account number, and IFSC code — encrypted at the application layer prior to database persistence.</li>
        <li><strong>Employment, Attendance &amp; Site Records:</strong> Department, designation, branch/region assignment, shift schedules, biometric terminal punch logs, project or branch geofence validation coordinates, leave applications, comp-offs, and overtime records.</li>
        <li><strong>Compensation, Tax &amp; Loan Records:</strong> Salary structures, monthly payslips, reimbursements, loan/advance schedules, income tax declarations, and Form 16 records.</li>
        <li><strong>Security &amp; Audit Telemetry:</strong> Sign-in timestamps, IP addresses, workflow approvals, and configuration change records maintained solely for fraud prevention and compliance auditing.</li>
      </ul>

      <h2>3. Purpose Limitation &amp; Zero Commercial Exploitation</h2>
      <p>
        {`Personal data stored in ${product} is used exclusively for human resource management, attendance verification, salary calculation, statutory returns, internal governance, and legal compliance. We never sell, rent, trade, or disclose employee personal data for advertising, marketing, behavioral profiling, or unrelated third-party commercial purposes.`}
      </p>

      <h2>4. Technical Safeguards &amp; Field-Level Encryption</h2>
      <p>
        {"Sensitive financial and statutory fields (bank account numbers, IFSC codes, PAN, UAN, Aadhaar-registered name, and sensitive onboarding drafts) are protected using authenticated Fernet encryption (AES-128-CBC with HMAC-SHA256 integrity verification) at the application layer, paired with separate HMAC-SHA256 blind indexes for exact-match validation without exposing plaintext. All communications are encrypted in transit over HTTPS/TLS, API responses enforce strict "}
        <code>Cache-Control: no-store</code>
        {" headers, and every request undergoes server-side role and scope verification. Comprehensive safeguards are documented in our "}
        <Link href={LEGAL_LINKS.security}>Security Policy</Link>.
      </p>

      <h2>5. Statutory &amp; Operational Retention Schedule</h2>
      <p>
        Personal data is retained only for as long as required to fulfill employment operations, statutory mandates, or legal defense
        obligations, after which it is securely purged or anonymized according to the schedule below:
      </p>
      <table className="cookie-table">
        <caption>{`Data retention schedule enforced by ${product}`}</caption>
        <thead>
          <tr>
            <th scope="col">Data Category</th>
            <th scope="col">Retention Period</th>
            <th scope="col">Governing Treatment</th>
          </tr>
        </thead>
        <tbody>
          {RETENTION_ROWS.map(([category, period, handling]) => (
            <tr key={category}>
              <td><strong>{category}</strong></td>
              <td style={{ whiteSpace: "nowrap" }}>{period}</td>
              <td>{handling}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2>6. Role-Based Access Governance (Least Privilege)</h2>
      <p>
        Access to personal and payroll records follows strict least-privilege principles enforced exclusively on the server through
        granular Role-Based Access Control (RBAC), branch/region scoping, and segregation-of-duties rules:
      </p>
      <table className="cookie-table">
        <caption>Authorized access boundaries by role</caption>
        <thead>
          <tr>
            <th scope="col">Role</th>
            <th scope="col">Permitted Scope of Access</th>
          </tr>
        </thead>
        <tbody>
          {ACCESS_ROWS.map(([role, scope]) => (
            <tr key={role}>
              <td style={{ whiteSpace: "nowrap" }}><strong>{role}</strong></td>
              <td>{scope}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2>7. Authorized Disclosures &amp; Sub-Processors</h2>
      <p>
        {"Disclosures outside the Organization occur strictly where mandated by law or essential to employment fulfillment: (a) statutory filings to government authorities including EPFO, ESIC, Income Tax authorities, and state labour departments; (b) salary disbursement files transmitted to authorized banking partners; and (c) organization-configured hosting, encrypted database, file storage, and transactional email infrastructure operating under confidentiality controls. Zero third-party advertising or tracking cookies are used (see our "}
        <Link href={LEGAL_LINKS.cookies}>Cookie Policy</Link>
        {")."}
      </p>

      <h2>8. Data Principal Rights &amp; Grievance Redressal</h2>
      <p>
        Subject to applicable Indian law and statutory record-keeping mandates, employees may:
      </p>
      <ul style={LIST_STYLE}>
        <li><strong>Right of Access:</strong> Review their own employment, attendance, leave, loan, and payslip records at any time through <strong>My Workspace</strong>.</li>
        <li><strong>Right to Correction &amp; Updating:</strong> Submit profile correction requests through HR so changes are verified, approved, and recorded in the audit trail.</li>
        <li><strong>Right to Erasure (Non-Statutory Data):</strong> Request deletion of non-statutory personal fields where retention is no longer legally required.</li>
        <li><strong>Grievance Redressal:</strong> Raise any privacy inquiry, data request, or grievance via the <strong>HR Help</strong> tab or directly with the Organization&apos;s HR Department / designated Grievance Officer.</li>
      </ul>

      <h2>9. Policy Governance &amp; Updates</h2>
      <p>
        {"This Privacy Policy should be read alongside our "}
        <Link href={LEGAL_LINKS.terms}>Terms &amp; Conditions</Link>
        {", "}
        <Link href={LEGAL_LINKS.cookies}>Cookie Policy</Link>
        {", and "}
        <Link href={LEGAL_LINKS.security}>Security Policy</Link>
        {". Material updates driven by statutory changes or system enhancements will be reflected with a revised effective date above."}
      </p>
    </LegalPageShell>
  );
}

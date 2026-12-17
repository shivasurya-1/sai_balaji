import InfoPage, { type InfoSection } from "@/components/dashboard/InfoPage";
import InfoHighlights, { type InfoHighlight } from "@/components/dashboard/InfoHighlights";
import InfoTable, { type InfoTableData } from "@/components/dashboard/InfoTable";
import { PRODUCT } from "@/lib/brand";

// What Sai Balaji HRMS keeps, for how long, and who can see it. Every line here matches actual backend behavior.
const HIGHLIGHTS: InfoHighlight[] = [
  { value: "8 years", label: "an employee record is kept after the person leaves (Income Tax and EPF)" },
  { value: "1 year", label: "biometric device enrolments are retained after exit, then auto-purged" },
  { value: "30 days", label: "bulk employee import details are kept after the import finishes" },
  { value: "Encrypted", label: "PAN, Aadhaar name, UAN, bank account and IFSC are encrypted at the application layer" },
];

const SECTIONS: InfoSection[] = [
  {
    icon: "ti-database", title: "What is kept, and why",
    points: [
      "Employee records are kept for payroll, statutory filing (EPF, ESIC, PT, TDS), benefits and workplace administration.",
      "Attendance, biometric punch logs, leave, expense, loan/advance, and work-from-home requests are kept with who decided them and when.",
      "Sensitive identifiers (PAN, Aadhaar-registered name, UAN, bank account number, IFSC) are encrypted with Fernet before database storage.",
    ],
  },
  {
    icon: "ti-clock-hour-4", title: "How long it is kept",
    points: [
      "After someone leaves, their record is kept for 8 years, for Income Tax and EPF record-keeping.",
      "Deactivating an employee does not delete the record: it is marked inactive and kept for statutory compliance.",
      "Non-statutory fields can be erased on request. Statutory records cannot be deleted early.",
      "Biometric device enrolments for exited employees or removed devices are purged automatically after the configured 1-year retention period.",
      "Details of a bulk employee import (the rows and any errors) are deleted 30 days after the import finishes.",
    ],
  },
  {
    icon: "ti-eye-check", title: "Who can see it",
    points: [
      "Access follows roles and permissions enforced on the server: people see only what their role and branch/region scope allow.",
      "A reporting manager sees their own team, not everyone.",
      "Important actions are written to an append-only audit log (who did what, when, and from which IP) that cannot be edited from the screens.",
    ],
  },
  {
    icon: "ti-user-question", title: "Your questions and requests",
    points: [
      "To see, correct or ask to erase your information, raise an HR help request from the HR help tab on your workspace.",
      "Corrections to your own profile go through HR so the change is recorded and approved.",
    ],
  },
];

const RETENTION_SCHEDULE: InfoTableData = {
  icon: "ti-calendar-time", title: "Retention schedule",
  intro: "How each kind of information is treated, in one place.",
  columns: ["Information", "How long", "What happens"],
  rows: [
    ["Employee record of someone who has left", "8 years", "Kept for tax and provident fund record-keeping. Statutory records are not removed earlier."],
    ["Employee record of a deactivated employee", "While kept for compliance", "Marked inactive, not deleted."],
    ["Non-statutory profile fields", "Until erasure is requested", "Can be erased on request through HR."],
    ["Biometric device enrolment & punch logs", "1 year after exit or device removal", "Marked removed on exit and purged automatically once the retention window ends."],
    ["Bulk employee import details", "30 days after the import finishes", "The rows and any errors are deleted."],
    ["Audit log entries", "Kept for audit", "Append-only record; cannot be edited from the screens."],
  ],
};

const ACCESS_BY_ROLE: InfoTableData = {
  icon: "ti-users", title: "Who sees what",
  intro: "Access follows roles and permissions. The server enforces it, not just the screens.",
  columns: ["Role", "What they can see"],
  rows: [
    ["Employee", "Their own information and their own requests."],
    ["Reporting manager", "Their own team, not everyone."],
    ["HR roles", "Employee information their role allows, limited to their own branch or region where set."],
    ["System administrators", "All branches, as their full-access role allows."],
  ],
};

export default function PrivacyPage() {
  return (
    <InfoPage
      icon="ti-info-circle"
      title="Privacy & retention"
      subtitle={`What ${PRODUCT.name} keeps about you, for how long, and who can see it.`}
      lead={<InfoHighlights items={HIGHLIGHTS} label="Key facts" />}
      sections={SECTIONS}
      extra={<><InfoTable {...RETENTION_SCHEDULE} /><InfoTable {...ACCESS_BY_ROLE} /></>}
      footnote="This page describes how the system works. Your company's own policy and the law apply. For the full policy, ask HR."
    />
  );
}

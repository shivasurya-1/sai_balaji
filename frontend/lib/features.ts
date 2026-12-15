// Sai Balaji: modules switched off in this installation (code kept). Turn one back on with its NEXT_PUBLIC_* variable
// set to "true" here AND the matching backend setting (ASSESSMENTS_ENABLED / FACE_ID_ENABLED / TIMESHEETS_ENABLED /
// LOAN_REQUESTS_ENABLED).
export const FEATURES = {
  assessments: process.env.NEXT_PUBLIC_ASSESSMENTS_ENABLED === "true",
  faceId: process.env.NEXT_PUBLIC_FACE_ID_ENABLED === "true",
  timesheets: process.env.NEXT_PUBLIC_TIMESHEETS_ENABLED === "true",
  /** Employees asking for a loan in the app. Off: they ask management, HR records the loan, the employee only views it. */
  loanRequests: process.env.NEXT_PUBLIC_LOAN_REQUESTS_ENABLED === "true",
} as const;

// Permission-catalogue modules (the codename prefix, e.g. "assessments.view") that belong to a switched-off feature.
// The permission editors hide them: granting access to a module nobody can open only confuses whoever sets up a role.
export const SWITCHED_OFF_PERMISSION_MODULES: ReadonlySet<string> = new Set([
  ...(FEATURES.assessments ? [] : ["assessments"]),
  ...(FEATURES.faceId ? [] : ["facial_recognition"]),
  ...(FEATURES.timesheets ? [] : ["timesheet"]),
]);

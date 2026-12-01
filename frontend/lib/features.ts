// Sai Balaji: modules switched off in this installation (code kept). Turn one back on with its NEXT_PUBLIC_* variable
// set to "true" here AND the matching backend setting (ASSESSMENTS_ENABLED / FACE_ID_ENABLED / TIMESHEETS_ENABLED).
export const FEATURES = {
  assessments: process.env.NEXT_PUBLIC_ASSESSMENTS_ENABLED === "true",
  faceId: process.env.NEXT_PUBLIC_FACE_ID_ENABLED === "true",
  timesheets: process.env.NEXT_PUBLIC_TIMESHEETS_ENABLED === "true",
} as const;

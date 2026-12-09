// The Education & Experience rules of the Hire wizard, read from Settings → Onboarding fields. Mirrors the backend's
// services_onboarding_requirements.py so Next, the sidebar count, the Review step and the server's final check agree.
//
// A row nobody typed into (the wizard always opens with one blank education and one blank experience row) is not an
// entry and never blocks. A started row must say what it is (Level + Institution, or Employer) and fill whatever
// Settings marks Required. "At least one qualification" applies only when its switch is on.

import { tr } from "@/lib/i18n/tr"
import type { EducationExperienceFieldConfig, OnboardingRequirementSettings } from "@/types/onboardingFieldConfig"

/** Before the setting loads (or if it can't): what a fresh installation has. */
export const DEFAULT_ONBOARDING_REQUIREMENTS: OnboardingRequirementSettings = { annual_ctc_required: true, education_entry_required: false }

// Entries arrive as the wizard's own EducationEntry / ExperienceEntry objects (or a resumed draft's JSON). Viewing one
// as a Row is safe: fields are only read, and text() treats anything that isn't a string as blank.
type Row = Record<string, unknown>

const EDUCATION_CONTENT_KEYS = ["level", "custom_level_label", "institution", "specialization", "percentage", "start_date", "end_date"]
// employment_type ("full_time") and is_current (false) are defaults the blank row already carries, so they don't count.
const EXPERIENCE_CONTENT_KEYS = ["employer_name", "designation", "start_date", "end_date", "responsibilities", "reason_for_leaving"]

const text = (row: Row, key: string): string => {
  const value = row[key]
  return typeof value === "string" ? value.trim() : ""
}
const isStarted = (row: Row, keys: string[]) => keys.some(key => text(row, key) !== "")

export const startedEducation = <T extends object>(entries: T[]): T[] => entries.filter(entry => isStarted(entry as Row, EDUCATION_CONTENT_KEYS))
export const startedExperience = <T extends object>(entries: T[]): T[] => entries.filter(entry => isStarted(entry as Row, EXPERIENCE_CONTENT_KEYS))

const requiredFields = (config: EducationExperienceFieldConfig[]) => config.filter(field => field.visible && field.required)

export interface EducationExperienceIssue {
  /** Which list the problem is in: the wizard marks that list (data-hw-field="education" / "experience"). */
  list: "education" | "experience"
  /** Readable label, e.g. "Institution for qualification 1". */
  message: string
}

/** Every missing item on the Education & Experience step. */
export function educationExperienceMissing(
  education: object[], experience: object[], config: { education: EducationExperienceFieldConfig[]; experience: EducationExperienceFieldConfig[] },
  requirements: OnboardingRequirementSettings,
): EducationExperienceIssue[] {
  const missing: EducationExperienceIssue[] = []
  const edu = (message: string) => missing.push({ list: "education", message })
  const exp = (message: string) => missing.push({ list: "experience", message })
  const startedEdu = startedEducation(education)
  if (startedEdu.length === 0 && requirements.education_entry_required) edu(tr("At least one qualification"))
  startedEdu.forEach((entry, index) => {
    const row = entry as Row
    const number = index + 1
    if (!text(row, "level")) edu(tr("Level for qualification {number}", { number }))
    if (!text(row, "institution")) edu(tr("Institution for qualification {number}", { number }))
    for (const field of requiredFields(config.education)) {
      if (!text(row, field.field_key)) edu(tr("{label} for qualification {number}", { label: tr(field.label), number }))
    }
  })
  startedExperience(experience).forEach((entry, index) => {
    const row = entry as Row
    const number = index + 1
    if (!text(row, "employer_name")) exp(tr("Employer for experience {number}", { number }))
    for (const field of requiredFields(config.experience)) {
      if (field.field_key === "end_date" && row.is_current === true) continue   // a current job has no end date yet
      if (!text(row, field.field_key)) exp(tr("{label} for experience {number}", { label: tr(field.label), number }))
    }
  })
  return missing
}

// Contact number and Aadhaar of a family member (a nominee is always one of them). Pure rules, shared by the Hire wizard, both
// onboarding pages and Edit full record, and matching the server's own checks (services_family_identity.py).

import { tr } from "@/lib/i18n/tr";

/** The document type of a family member's Aadhaar card in a hire draft. Never "aadhaar_card": that is the employee's own. */
export const FAMILY_AADHAAR_TYPE = "family_aadhaar";
export const AADHAAR_LENGTH = 12;
const MOBILE_LENGTH = 10;
const MOBILE_RE = /^[6-9]\d{9}$/;

export interface FamilyIdentity {
  name: string;
  contact_number?: string;
  /** Only what was typed here. A saved number never comes back from the server, so an empty value means "unchanged". */
  aadhaar_number?: string;
  /** Saved number with all but the last four digits hidden. */
  aadhaar_masked?: string;
  aadhaar_document_name?: string;
}

/** What to keep of a typed or pasted mobile: "+91 98765 01234" and "098765 01234" both become "9876501234". */
export function contactDigits(raw: string): string {
  let digits = raw.replace(/\D/g, "");
  if (digits.length > MOBILE_LENGTH) digits = digits.replace(/^0+/, "");
  if (digits.length > MOBILE_LENGTH && digits.startsWith("91")) digits = digits.slice(2);
  return digits.slice(0, MOBILE_LENGTH);
}

export function aadhaarDigits(raw: string): string {
  return raw.replace(/\D/g, "").slice(0, AADHAAR_LENGTH);
}

/** "234567890123" -> "2345 6789 0123", the way it is printed on the card. */
export function groupAadhaar(digits: string): string {
  return digits.replace(/(\d{4})(?=\d)/g, "$1 ");
}

export function maskedAadhaar(person: FamilyIdentity): string {
  const typed = person.aadhaar_number ?? "";
  return typed.length === AADHAAR_LENGTH ? `XXXX XXXX ${typed.slice(-4)}` : person.aadhaar_masked ?? "";
}

export function contactProblem(value = ""): string | null {
  return value === "" || MOBILE_RE.test(value) ? null : tr("Enter a 10-digit mobile number that starts with 6, 7, 8 or 9.");
}

export function aadhaarProblem(value = ""): string | null {
  return value === "" || aadhaarDigits(value).length === AADHAAR_LENGTH ? null : tr("Aadhaar must be exactly 12 digits.");
}

/** The first thing to correct in the list, or null. A person with no name is not saved, so details typed for them would be lost. */
export function familyIdentityProblem(people: FamilyIdentity[]): string | null {
  for (const person of people) {
    const name = person.name.trim();
    if (!name && (person.contact_number || person.aadhaar_number)) return tr("Enter the name of the family member whose contact or Aadhaar details you added.");
    const problem = contactProblem(person.contact_number) ?? aadhaarProblem(person.aadhaar_number);
    if (problem) return `${name}: ${problem}`;
  }
  return null;
}

/** The fields to send when saving a person. The Aadhaar number goes only when a new one was typed, so the saved one is never emptied. */
export function identityPayload(person: FamilyIdentity): { contact_number: string; aadhaar_number?: string } {
  const contact_number = person.contact_number ?? "";
  return person.aadhaar_number ? { contact_number, aadhaar_number: person.aadhaar_number } : { contact_number };
}

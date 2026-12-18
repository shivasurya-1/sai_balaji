"use client";

// Documents step for the Hire wizard — real file uploads against the
// HireAction (see backend HireActionDocument), copied onto real
// EmployeeDocument rows at Stage 2 (HireActionCompleteView). PAN/Aadhaar
// uploaded here or from the Statutory step's own inline upload show up in
// both places, since both read/write the same underlying document list.

import { useEffect, useRef } from "react";
import DocUploadButton, { type HireDocument } from "@/components/DocUploadButton";
import DateInput from "@/components/shared/DateInput";
import { useT } from "@/hooks/useI18n";
import type { DocumentTypeConfig } from "@/types/documentTypeConfig";

export type { HireDocument };

export interface DocItem { key: string; label: string; required: boolean; category: string }

const CATEGORY_ORDER = ["Identity", "Education & Experience", "Financial", "Onboarding", "Additional documents"];

// Which section each built-in type is listed under, and the checklist used only if Settings → Document types could not be
// loaded. What is required is NOT decided here: it comes from that setting (docItemsFromConfig), the same rule the backend's
// hire gate applies, so a document HR makes optional or hides there stops being demanded here too.
const BUILT_IN_DOCS: Omit<DocItem, "required">[] = [
  { key: "pan_card",            label: "PAN Card",            category: "Identity" },
  { key: "aadhaar_card",        label: "Aadhaar Card",        category: "Identity" },
  { key: "passport_photo",      label: "Passport Photo",      category: "Identity" },
  { key: "tenth_certificate",   label: "10th Certificate",    category: "Education & Experience" },
  { key: "twelfth_certificate", label: "12th Certificate",    category: "Education & Experience" },
  { key: "degree_certificate",  label: "Degree Certificate",  category: "Education & Experience" },
  { key: "experience_letter",   label: "Experience Letter",   category: "Education & Experience" },
  { key: "bank_passbook",       label: "Bank Passbook (First Page)", category: "Financial" },
  { key: "cancelled_cheque",    label: "Cancelled Cheque",    category: "Financial" },
  { key: "latest_payslips",     label: "Latest Payslips",     category: "Financial" },
  { key: "signed_offer_letter", label: "Signed Offer Letter", category: "Onboarding" },
  { key: "address_proof",       label: "Address Proof",       category: "Onboarding" },
];
const CATEGORY_BY_KEY: Record<string, string> = Object.fromEntries(BUILT_IN_DOCS.map(d => [d.key, d.category]));

/** The checklist rows from Settings → Document types: visible types only, with HR's label and required flag. `null` (the
 *  setting could not be loaded) falls back to the built-in list with nothing required; the backend still checks at hire. */
export function docItemsFromConfig(config: DocumentTypeConfig[] | null): DocItem[] {
  if (!config) return BUILT_IN_DOCS.map(d => ({ ...d, required: false }));
  const categoryRank = (key: string) => CATEGORY_ORDER.indexOf(CATEGORY_BY_KEY[key] ?? "Additional documents");
  return config
    .filter(c => c.visible)
    .sort((a, b) => categoryRank(a.type_key) - categoryRank(b.type_key) || a.order - b.order)
    .map(c => ({
      key: c.type_key, label: c.label, required: c.required,
      category: CATEGORY_BY_KEY[c.type_key] ?? "Additional documents",
    }));
}

/** The documents that gate Next, the sidebar count and the Review step: exactly the rows marked with an asterisk. */
export function requiredDocsOf(items: DocItem[]): { key: string; label: string }[] {
  return items.filter(d => d.required).map(d => ({ key: d.key, label: d.label }));
}

/** The document type a qualification's certificate is filed under: SSC is the 10th certificate, Intermediate the 12th, anything else the
 *  degree certificate. The Education step uses it when a certificate is attached to an entry, so this step recognises it. */
export function certificateTypeForLevel(level: string): string {
  if (level === "ssc") return "tenth_certificate";
  if (level === "intermediate") return "twelfth_certificate";
  return "degree_certificate";
}

export interface VerificationDraft {
  verification_status: string; verification_completed_on: string; verification_provider: string;
}
export const EMPTY_VERIFICATION: VerificationDraft = { verification_status: "not_initiated", verification_completed_on: "", verification_provider: "" };

interface Props {
  /** The checklist rows, from docItemsFromConfig. */
  items: DocItem[];
  documents: HireDocument[];
  uploading: string | null;
  error: string;
  onUpload: (documentType: string, file: File) => void;
  onDelete: (doc: HireDocument) => void;
  verification: VerificationDraft;
  onVerificationChange: (v: VerificationDraft) => void;
  /** Experience Letter only makes sense once at least one prior employer has
   * actually been added on the Education & Experience step — asking for it
   * on a first job with no experience entries at all is a dead requirement. */
  hasExperienceEntries: boolean;
  /** Messages for required documents still missing, by "doc_<type>" (the Hire wizard, after Next was pressed). */
  missing?: Record<string, string>;
}

// These two can also be attached per qualification/employer on the
// Education & Experience step (one certificate per entry) — that's in
// addition to, not instead of, uploading one directly here.
const PER_ENTRY_TYPES = new Set(["degree_certificate", "tenth_certificate", "twelfth_certificate", "experience_letter"]);

export default function DocumentsChecklistStep({ items: allItems, documents, uploading, error, onUpload, onDelete, verification, onVerificationChange, hasExperienceEntries, missing = {} }: Props) {
  const t = useT();
  // The Experience Letter is only asked for once an employer is listed — but a letter that is already on file must
  // always be shown (Edit full record opens employees whose experience was never entered as separate rows).
  const hasExperienceLetter = documents.some(d => d.document_type === "experience_letter");
  const items = allItems.filter(d => d.key !== "experience_letter" || hasExperienceEntries || hasExperienceLetter);
  const categories = Array.from(new Set(items.map(d => d.category)));
  // Any uploaded type this checklist has no row for (a hidden, custom or older document type) is listed too, never hidden.
  const knownKeys = new Set(items.map(d => d.key));
  const otherDocuments = documents.filter(d => !knownKeys.has(d.document_type) && !d.entry_ref);
  const docFor = (key: string) => documents.find(d => d.document_type === key && !d.entry_ref);
  const entryDocsFor = (key: string) => documents.filter(d => d.document_type === key && d.entry_ref);
  const perEntryCount = (key: string) => entryDocsFor(key).length;

  // The alert lives at the top of a long, scrollable checklist — a failed
  // upload down in Financial/Onboarding otherwise sets `error` off-screen
  // above the user's current scroll position, so it never becomes visible
  // even though it's genuinely in the DOM (looked like a "silent" 400 that
  // only showed up in the network console).
  const errorRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (error) errorRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [error]);

  return (
    <div className="mstep on">
      {error && (
        <div ref={errorRef} className="alert alert-error mb-16"><i className="ti ti-alert-circle" /><div>{error}</div></div>
      )}
      {categories.map(cat => (
        <div key={cat} className="mb-5">
          <div className="hw-section">{t(cat)}</div>
          <div className="space-y-2">
            {items.filter(d => d.category === cat).map(d => (
              <div key={d.key} className="hw-field flex items-center justify-between px-3.5 py-3 rounded-lg border border-[var(--outline-v)]"
                data-hw-field={`doc_${d.key}`} data-hw-invalid={missing[`doc_${d.key}`] ? "true" : undefined}>
                <div className="flex items-center gap-2">
                  <span className="text-[13px] font-semibold">{t(d.label)}</span>
                  {/* A required document is marked with the app's standard red asterisk, as on every form field. An optional one
                      carries no label: nothing marked means nothing is demanded. */}
                  {d.required && <span className="req text-[13px] font-bold" title={t("Required")} aria-label={t("required")}>*</span>}
                  {missing[`doc_${d.key}`] && <span className="field-error-msg" role="alert" style={{ margin: 0 }}>{t("Upload this to continue")}</span>}
                </div>
                <div className="flex items-center gap-2">
                  {PER_ENTRY_TYPES.has(d.key) && !docFor(d.key) && perEntryCount(d.key) > 0 ? (
                    // Already attached on the Education & experience step: shown as uploaded here, and not asked for again.
                    <div className="flex items-center gap-2" style={{ fontSize: 12, minWidth: 0 }}>
                      <span className="badge badge-success" style={{ whiteSpace: "nowrap" }}><i className="ti ti-circle-check" /> {t("Uploaded")}</span>
                      <span style={{ color: "var(--on-variant)" }}>
                        {perEntryCount(d.key) === 1 ? entryDocsFor(d.key)[0].file_name : t("{count} files", { count: perEntryCount(d.key) })} · {t("attached in Education & experience")}
                      </span>
                    </div>
                  ) : (
                    <DocUploadButton
                      documentType={d.key}
                      label={t(d.label)}
                      existing={docFor(d.key)}
                      uploading={uploading === d.key}
                      onUpload={onUpload}
                      onDelete={onDelete}
                    />
                  )}
                  {PER_ENTRY_TYPES.has(d.key) && docFor(d.key) && perEntryCount(d.key) > 0 && (
                    <span style={{ fontSize: 11, color: "var(--on-variant)" }}>
                      {t("+ {count} more attached in Education & experience", { count: perEntryCount(d.key) })}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}

      {otherDocuments.length > 0 && (
        <div className="mb-5">
          <div className="hw-section">{t("Other documents")}</div>
          <div className="space-y-2">
            {otherDocuments.map(doc => (
              <div key={doc.id} className="flex items-center justify-between px-3.5 py-3 rounded-lg border border-[var(--outline-v)]">
                <span className="text-[13px] font-semibold">{doc.document_type_display || doc.document_type}</span>
                <DocUploadButton
                  documentType={doc.document_type}
                  label={doc.document_type_display || doc.document_type}
                  existing={doc}
                  uploading={uploading === doc.document_type}
                  onUpload={onUpload}
                  onDelete={onDelete}
                />
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="hw-section">{t("Background verification")}</div>
      <div className="grid grid-cols-3 gap-3">
        <div>
          <label className="block text-[12.5px] font-semibold mb-1.5">{t("Verification status")}</label>
          <select value={verification.verification_status}
            onChange={e => onVerificationChange({ ...verification, verification_status: e.target.value })}
            className="w-full px-3.5 py-2.5 rounded-lg border border-[var(--outline-v)] text-[13px] bg-[var(--surface)] cursor-pointer">
            <option value="not_initiated">{t("Not initiated")}</option>
            <option value="in_progress">{t("In progress")}</option>
            <option value="completed">{t("Completed")}</option>
          </select>
        </div>
        <div>
          <label className="block text-[12.5px] font-semibold mb-1.5">{t("Completed on")}</label>
          <DateInput value={verification.verification_completed_on}
            onChange={iso => onVerificationChange({ ...verification, verification_completed_on: iso })}
            className="w-full px-3.5 py-2.5 rounded-lg border border-[var(--outline-v)] text-[13px] bg-[var(--surface)]" />
        </div>
        <div>
          <label className="block text-[12.5px] font-semibold mb-1.5">{t("Provider / case reference")}</label>
          <input value={verification.verification_provider}
            onChange={e => onVerificationChange({ ...verification, verification_provider: e.target.value })}
            placeholder={t("Agency and reference")} className="w-full px-3.5 py-2.5 rounded-lg border border-[var(--outline-v)] text-[13px] bg-[var(--surface)]" />
        </div>
      </div>
    </div>
  );
}

// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";

// The REAL checklist; only the upload button (which needs the upload machinery) is a stub.
vi.mock("@/components/DocUploadButton", () => ({ default: ({ label }: { label: string }) => <button type="button">Upload {label}</button> }));

import DocumentsChecklistStep, { certificateTypeForLevel, docItemsFromConfig, requiredDocsOf, EMPTY_VERIFICATION, type DocItem } from "./DocumentsChecklistStep";
import type { DocumentTypeConfig } from "@/types/documentTypeConfig";

afterEach(() => cleanup());

/** Settings → Document types as a fresh install seeds it (the migrations' defaults). */
const row = (type_key: string, label: string, order: number, required: boolean, visible = true): DocumentTypeConfig => ({
  type_key, label, order, required, visible, allow_multiple: false, is_custom: false, is_locked: false, updated_at: "2026-12-01",
});
const SEEDED: DocumentTypeConfig[] = [
  row("pan_card", "PAN Card", 0, true), row("aadhaar_card", "Aadhaar Card", 1, true), row("degree_certificate", "Degree Certificate", 2, true),
  row("experience_letter", "Experience Letter", 3, false), row("passport_photo", "Passport Photo", 4, false), row("cancelled_cheque", "Cancelled Cheque", 5, false),
  row("latest_payslips", "Latest Payslips", 7, false), row("signed_offer_letter", "Signed Offer Letter", 8, false), row("address_proof", "Address Proof", 9, false),
  row("tenth_certificate", "10th Certificate", 10, true), row("twelfth_certificate", "12th Certificate", 11, true),
];

function mount(items: DocItem[] = docItemsFromConfig(SEEDED)) {
  return render(
    <DocumentsChecklistStep
      items={items} documents={[]} uploading={null} error="" onUpload={vi.fn()} onDelete={vi.fn()}
      verification={EMPTY_VERIFICATION} onVerificationChange={vi.fn()} hasExperienceEntries
    />,
  );
}

/** The row (the bordered flex box) that holds a document's label. */
const rowOf = (label: string) => screen.getByText(label).closest("div.flex.items-center.justify-between") as HTMLElement;

const REQUIRED = ["PAN Card", "Aadhaar Card", "10th Certificate", "12th Certificate", "Degree Certificate"];
const OPTIONAL = ["Passport Photo", "Experience Letter", "Cancelled Cheque", "Latest Payslips", "Signed Offer Letter", "Address Proof"];

describe("Hire wizard > Documents step labels", () => {
  it("never shows the word 'Required' as a pill any more", () => {
    mount();
    expect(screen.queryByText("Required")).toBeNull();
  });

  it.each(REQUIRED)("marks %s as required with a red asterisk", label => {
    mount();
    const mark = within(rowOf(label)).getByTitle("Required");
    expect(mark.textContent).toBe("*");
    expect(mark.className).toContain("req");               // the app's standard required mark (red, light and dark)
    expect(mark.getAttribute("aria-label")).toBe("required"); // read out as "required", not as a bare asterisk
    expect(within(rowOf(label)).queryByText("Optional")).toBeNull();
  });

  it.each(OPTIONAL)("marks %s with no asterisk and no label: nothing marked means nothing is demanded", label => {
    mount();
    expect(within(rowOf(label)).queryByText("Optional")).toBeNull();
    expect(within(rowOf(label)).queryByTitle("Required")).toBeNull();
  });

  it("shows exactly one asterisk per required document", () => {
    mount();
    expect(screen.getAllByTitle("Required")).toHaveLength(REQUIRED.length);
  });
});

describe("Hire wizard > required documents follow Settings → Document types", () => {
  it("with the seeded settings, gate on the five marked with an asterisk", () => {
    expect(requiredDocsOf(docItemsFromConfig(SEEDED)).map(d => d.key).sort()).toEqual(
      ["aadhaar_card", "degree_certificate", "pan_card", "tenth_certificate", "twelfth_certificate"],
    );
  });

  it("stop demanding a document HR made optional, and drop one HR hid", () => {
    const edited = SEEDED.map(c =>
      c.type_key === "twelfth_certificate" ? { ...c, required: false }
      : c.type_key === "tenth_certificate" ? { ...c, visible: false }
      : c);
    const items = docItemsFromConfig(edited);
    const required = requiredDocsOf(items).map(d => d.key);
    expect(required).not.toContain("twelfth_certificate");
    expect(required).not.toContain("tenth_certificate");
    mount(items);
    expect(within(rowOf("12th Certificate")).queryByTitle("Required")).toBeNull();
    expect(screen.queryByText("10th Certificate")).toBeNull();
  });

  it("demand a custom document type HR added as required, under Additional documents", () => {
    const items = docItemsFromConfig([...SEEDED, { ...row("police_verification", "Police Verification", 12, true), is_custom: true }]);
    expect(requiredDocsOf(items).map(d => d.key)).toContain("police_verification");
    expect(items.find(d => d.key === "police_verification")?.category).toBe("Additional documents");
  });

  it("demand nothing when the settings could not be loaded (the backend still checks at hire)", () => {
    expect(requiredDocsOf(docItemsFromConfig(null))).toEqual([]);
  });
});

describe("Hire wizard > a certificate attached on the Education & experience step is not asked for again", () => {
  const entryDoc = (document_type: string, entry_ref: string, file_name: string) => ({
    id: `${document_type}-${entry_ref}`, document_type, document_type_display: document_type, entry_ref, file_name, file_size: 1000, uploaded_at: "2026-11-17",
  });
  const mountWith = (documents: ReturnType<typeof entryDoc>[]) => render(
    <DocumentsChecklistStep
      items={docItemsFromConfig(SEEDED)} documents={documents} uploading={null} error="" onUpload={vi.fn()} onDelete={vi.fn()}
      verification={EMPTY_VERIFICATION} onVerificationChange={vi.fn()} hasExperienceEntries
    />,
  );

  it("files an SSC certificate as the 10th, an Intermediate one as the 12th, and anything else as the degree certificate", () => {
    expect(certificateTypeForLevel("ssc")).toBe("tenth_certificate");
    expect(certificateTypeForLevel("intermediate")).toBe("twelfth_certificate");
    for (const level of ["diploma", "bachelors", "masters", "doctorate", "other", ""]) expect(certificateTypeForLevel(level)).toBe("degree_certificate");
  });

  it("shows the 10th certificate as uploaded, with its file name, and offers no second upload", () => {
    mountWith([entryDoc("tenth_certificate", "e1", "ssc-memo.pdf")]);
    const row = rowOf("10th Certificate");
    expect(within(row).getByText("Uploaded")).toBeTruthy();
    expect(within(row).getByText(/ssc-memo\.pdf/)).toBeTruthy();
    expect(within(row).queryByRole("button")).toBeNull();
  });

  it("still asks for the certificates that were not attached there", () => {
    mountWith([entryDoc("tenth_certificate", "e1", "ssc-memo.pdf")]);
    expect(within(rowOf("12th Certificate")).getByRole("button", { name: /Upload 12th Certificate/ })).toBeTruthy();
    expect(within(rowOf("Degree Certificate")).getByRole("button", { name: /Upload Degree Certificate/ })).toBeTruthy();
  });

  it("counts several attached degrees as one satisfied row", () => {
    mountWith([entryDoc("degree_certificate", "e3", "btech.pdf"), entryDoc("degree_certificate", "e4", "mtech.pdf")]);
    const row = rowOf("Degree Certificate");
    expect(within(row).getByText("Uploaded")).toBeTruthy();
    expect(within(row).getByText(/2 files/)).toBeTruthy();
    expect(within(row).queryByRole("button")).toBeNull();
  });

  it("shows the experience letter as uploaded when one is attached to an employer", () => {
    mountWith([entryDoc("experience_letter", "x1", "relieving.pdf")]);
    expect(within(rowOf("Experience Letter")).getByText("Uploaded")).toBeTruthy();
  });

  it("is not satisfied by a standalone file in the wrong place: a PAN file attached to an entry does not count", () => {
    mountWith([entryDoc("pan_card", "e1", "pan.pdf")]);
    expect(within(rowOf("PAN Card")).getByRole("button", { name: /Upload PAN Card/ })).toBeTruthy();
  });
});

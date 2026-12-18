"use client";

// Contact number, Aadhaar number and Aadhaar card upload of one family member. Shown on the family card, and again under a nominee
// (the same person, so both edit the same values).

import { useId, useState } from "react";
import DocUploadButton from "@/components/DocUploadButton";
import FieldError from "@/components/shared/FieldError";
import { useT } from "@/hooks/useI18n";
import { aadhaarDigits, aadhaarProblem, contactDigits, contactProblem, FAMILY_AADHAAR_TYPE, groupAadhaar } from "@/lib/familyIdentity";
import type { FamilyEntry, FamilyFiles } from "./familyNominationTypes";

interface Props {
  entry: FamilyEntry;
  files?: FamilyFiles;
  onChange: (field: keyof FamilyEntry, value: string) => void;
  /** Edit full record styles its fields with "f" / "finput"; the wizards use "field-group" / "field-input". */
  isCompact?: boolean;
}

export default function FamilyIdentityFields({ entry, files, onChange, isCompact = false }: Props) {
  const t = useT();
  const uid = useId();
  // A half-typed number is not an error yet: the message appears once the person leaves the field.
  const [left, setLeft] = useState<{ contact?: boolean; aadhaar?: boolean }>({});
  const group = isCompact ? "f" : "field-group";
  const label = isCompact ? undefined : "field-label";
  const input = isCompact ? "finput" : "field-input";
  const contact = entry.contact_number ?? "";
  const aadhaar = aadhaarDigits(entry.aadhaar_number ?? "");
  return (
    <>
      <div className={group}>
        <label className={label} htmlFor={`${uid}-contact`}>{t("Contact number")}</label>
        <input id={`${uid}-contact`} className={input} type="tel" inputMode="numeric" autoComplete="off" placeholder={t("10-digit mobile number")}
          value={contact} onChange={event => onChange("contact_number", contactDigits(event.target.value))} onBlur={() => setLeft(previous => ({ ...previous, contact: true }))} />
        <FieldError message={left.contact ? contactProblem(contact) : null} />
      </div>
      <div className={group}>
        <label className={label} htmlFor={`${uid}-aadhaar`}>{t("Aadhaar number")}</label>
        <input id={`${uid}-aadhaar`} className={input} inputMode="numeric" autoComplete="off" placeholder={entry.aadhaar_masked || "0000 0000 0000"}
          value={groupAadhaar(aadhaar)} onChange={event => onChange("aadhaar_number", aadhaarDigits(event.target.value))} onBlur={() => setLeft(previous => ({ ...previous, aadhaar: true }))} />
        <FieldError message={left.aadhaar ? aadhaarProblem(aadhaar) : null} />
        {entry.aadhaar_masked && !aadhaar && <p style={{ fontSize: 11.5, color: "var(--muted)", margin: "4px 0 0" }}>{t("Saved. Type a number only to replace it.")}</p>}
      </div>
      {files && (
        <div className={group}>
          <label className={label}>{t("Aadhaar card")}</label>
          <div style={{ minHeight: 40, display: "flex", alignItems: "center" }}>
            <DocUploadButton documentType={FAMILY_AADHAAR_TYPE} label={t("Aadhaar card")} entryRef={entry.id} existing={files.fileOf(entry)}
              statusLabel={files.isWaiting?.(entry.id) ? t("Uploads when you save") : undefined}
              uploading={files.isUploading(entry.id)} onUpload={(_type, file) => files.onPick(entry.id, file)} onDelete={files.canRemove(entry.id) ? files.onRemove : undefined} />
          </div>
        </div>
      )}
    </>
  );
}

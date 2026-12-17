"use client";

// Under a picked nominee: which of contact number, Aadhaar number and Aadhaar card are there, and a button to fill them in on the
// spot. They belong to the family member, so what is typed here also shows on the family card.

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { maskedAadhaar } from "@/lib/familyIdentity";
import FamilyIdentityFields from "./FamilyIdentityFields";
import type { FamilyEntry, FamilyFiles } from "./familyNominationTypes";

interface Props {
  member: FamilyEntry;
  files?: FamilyFiles;
  onChange: (field: keyof FamilyEntry, value: string) => void;
  isCompact?: boolean;
}

export default function NomineeIdentity({ member, files, onChange, isCompact }: Props) {
  const t = useT();
  const [isOpen, setIsOpen] = useState(false);
  const aadhaar = maskedAadhaar(member);
  const items = [
    { key: "contact", text: member.contact_number || t("No contact number"), isDone: !!member.contact_number },
    { key: "aadhaar", text: aadhaar ? t("Aadhaar {number}", { number: aadhaar }) : t("No Aadhaar number"), isDone: aadhaar !== "" },
    ...(files ? [{ key: "card", text: files.fileOf(member) ? t("Aadhaar card added") : t("No Aadhaar card"), isDone: !!files.fileOf(member) }] : []),
  ];
  const isComplete = items.every(item => item.isDone);
  return (
    <div style={{ marginTop: 6 }}>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center", fontSize: 12 }}>
        {items.map(item => (
          <span key={item.key} style={{ display: "inline-flex", alignItems: "center", gap: 4, color: item.isDone ? "var(--ink-2)" : "var(--muted)" }}>
            <i className={`ti ${item.isDone ? "ti-circle-check" : "ti-circle-dashed"}`} aria-hidden="true" style={{ color: item.isDone ? "var(--ok)" : "var(--faint)" }} /> {item.text}
          </span>
        ))}
        <button type="button" className="rvbtn" aria-expanded={isOpen} onClick={() => setIsOpen(open => !open)}>
          {isOpen ? t("Done") : isComplete ? t("Edit contact & Aadhaar") : t("Add contact & Aadhaar")}
        </button>
      </div>
      {isOpen && (
        <div style={{ marginTop: 10, padding: 12, borderRadius: 10, background: "var(--surface-2)", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 12 }}>
          <FamilyIdentityFields entry={member} files={files} onChange={onChange} isCompact={isCompact} />
        </div>
      )}
    </div>
  );
}

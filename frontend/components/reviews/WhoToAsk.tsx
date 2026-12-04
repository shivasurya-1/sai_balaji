"use client";

// Question 1 of the "what next?" card: the likely people, already named (tap one or several to ask them together), and
// "someone else" for anyone in the company.

import { useState } from "react";
import EmployeePickerField, { type PickedEmployee } from "@/app/dashboard/separation/_components/EmployeePickerField";
import { useT } from "@/hooks/useI18n";
import type { ChosenPerson } from "@/hooks/useWhatNextForm";
import type { SuggestedPerson } from "@/types/reviewCase";

interface WhoToAskProps {
  suggestions: SuggestedPerson[];
  chosen: ChosenPerson[];
  onToggle: (person: ChosenPerson) => void;
  /** People who already have an open request on this review: shown, but not pickable. */
  busyIds: string[];
}

export default function WhoToAsk({ suggestions, chosen, onToggle, busyIds }: WhoToAskProps) {
  const t = useT();
  const [isSearching, setIsSearching] = useState(false);
  const [picked, setPicked] = useState<PickedEmployee | null>(null);
  const extra = chosen.filter(person => !suggestions.some(item => item.user_id === person.id));

  function addPicked(employee: PickedEmployee | null) {
    setPicked(null);
    const id = employee?.uuid || employee?.code || "";  // the server accepts a user id or an employee code
    if (!employee || !id || chosen.some(person => person.id === id)) return;
    onToggle({ id, name: employee.name, role: "other", roleLabel: t("Someone else") });
    setIsSearching(false);
  }

  return (
    <div>
      <div className="rv-choice-row">
        {suggestions.map(person => {
          const isOn = chosen.some(item => item.id === person.user_id);
          const isBusy = busyIds.includes(person.user_id);
          return (
            <button key={person.user_id} type="button" className={`rv-pick${isOn ? " on" : ""}`} aria-pressed={isOn} disabled={isBusy}
              title={isBusy ? t("Already asked; waiting for their input") : undefined}
              onClick={() => onToggle({ id: person.user_id, name: person.name, role: person.role, roleLabel: person.role_label })}
              style={isBusy ? { opacity: 0.55, cursor: "not-allowed" } : undefined}>
              <i className={`ti ${isOn ? "ti-circle-check-filled" : "ti-circle"}`} aria-hidden="true"
                style={{ fontSize: 18, color: isOn ? "var(--brand)" : "var(--faint)" }} />
              <span>
                <span className="rv-pick-name" style={{ display: "block" }}>{person.name}</span>
                <span className="rv-pick-role">{t(person.role_label)}{person.note ? ` · ${person.note}` : ""}{isBusy ? ` · ${t("waiting")}` : ""}</span>
              </span>
            </button>
          );
        })}
        {extra.map(person => (
          <button key={person.id} type="button" className="rv-pick on" aria-pressed onClick={() => onToggle(person)}>
            <i className="ti ti-circle-check-filled" aria-hidden="true" style={{ fontSize: 18, color: "var(--brand)" }} />
            <span><span className="rv-pick-name" style={{ display: "block" }}>{person.name}</span>
              <span className="rv-pick-role">{person.roleLabel}</span></span>
          </button>
        ))}
      </div>
      <div style={{ marginTop: 10 }}>
        {isSearching
          ? <EmployeePickerField value={picked} onChange={addPicked} />
          : <button type="button" className="btn btn-ghost btn-sm" onClick={() => setIsSearching(true)}>
              <i className="ti ti-user-search" aria-hidden="true" /> {t("Someone else…")}
            </button>}
      </div>
    </div>
  );
}

"use client";

import { useT } from "@/hooks/useI18n";
import type { ModuleCode, ModuleState } from "@/types/modules";

interface ModuleSwitchListProps {
  modules: ModuleState[];
  canEdit: boolean;
  savingCode: ModuleCode | null;
  onToggle: (code: ModuleCode, enabled: boolean) => void;
}

/** One row per optional module with an on/off checkbox (read-only for anyone without settings.edit). */
export default function ModuleSwitchList({ modules, canEdit, savingCode, onToggle }: ModuleSwitchListProps) {
  const t = useT();
  return (
    <div className="card" style={{ padding: 20, display: "flex", flexDirection: "column", gap: 14 }}>
      {modules.map(module => (
        <label key={module.code} style={{ display: "flex", gap: 10, alignItems: "center", fontWeight: 600 }}>
          <input
            type="checkbox"
            checked={module.enabled}
            disabled={!canEdit || savingCode !== null}
            onChange={event => onToggle(module.code, event.target.checked)}
            aria-label={t(module.label)}
          />
          <span>{t(module.label)}</span>
          <span style={{ fontWeight: 400, fontSize: 12, color: "var(--on-variant)" }}>
            {savingCode === module.code ? t("Saving…") : module.enabled ? t("On") : t("Off")}
          </span>
        </label>
      ))}
      {!canEdit && <span style={{ fontSize: 12, color: "var(--on-variant)" }}>{t("Only Admin can switch modules on or off.")}</span>}
    </div>
  );
}

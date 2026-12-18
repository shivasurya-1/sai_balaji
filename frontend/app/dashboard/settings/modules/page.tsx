"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { saveModule, useModules } from "@/hooks/useModules";
import type { ModuleCode } from "@/types/modules";
import ModuleSwitchList from "./_components/ModuleSwitchList";

/** Settings > Modules: the optional modules this company uses. A switched-off module leaves the menus, dashboards,
 *  approvals and settings, its pages and API refuse, and its reminders stop. Switching it back on restores everything. */
export default function ModulesSettingsPage() {
  const t = useT();
  const { modules, canEdit, loading, refetch } = useModules();
  const [savingCode, setSavingCode] = useState<ModuleCode | null>(null);
  const [message, setMessage] = useState<{ text: string; isError: boolean } | null>(null);

  async function toggle(code: ModuleCode, enabled: boolean) {
    setSavingCode(code);
    setMessage(null);
    try {
      await saveModule(code, enabled);
      setMessage({ text: enabled ? t("Module switched on.") : t("Module switched off."), isError: false });
      refetch();
    } catch (err: unknown) {
      setMessage({ text: err instanceof Error ? err.message : t("Could not change the module."), isError: true });
    } finally {
      setSavingCode(null);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <div className="page-title">{t("Modules")}</div>
          <div className="page-sub">{t("Switch optional modules on or off for the whole company. People see the change when they next sign in or refresh.")}</div>
        </div>
      </div>
      {message && <div className={`alert ${message.isError ? "alert-error" : "alert-success"}`}>{message.text}</div>}
      {loading && modules.length === 0
        ? <div className="empty-state"><div className="empty-state-desc">{t("Loading…")}</div></div>
        : <ModuleSwitchList modules={modules} canEdit={canEdit} savingCode={savingCode} onToggle={toggle} />}
    </div>
  );
}

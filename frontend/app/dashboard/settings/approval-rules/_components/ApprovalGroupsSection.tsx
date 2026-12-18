"use client";

// Approval rules per group of employees, under the company-wide rules. Each group shows who it covers and, per workflow, its
// levels in words; a workflow a group does not set falls to the next matching group, then to the company-wide rule above.

import { useT } from "@/hooks/useI18n";
import { useApprovalGroups } from "@/hooks/useApprovalGroups";
import { describeCriteria, describeLevels, groupToForm } from "@/lib/approvalGroups";
import type { GroupWorkflowType } from "@/types/approvalGroups";
import ApprovalGroupFormModal from "./ApprovalGroupFormModal";
import ApprovalLevelsModal from "./ApprovalLevelsModal";
import { BRAND, tint } from "./approvalFlowView";

export default function ApprovalGroupsSection() {
  const t = useT();
  const state = useApprovalGroups();
  const { groups, options } = state;
  const workflows = options?.workflows ?? [];

  return (
    <section aria-label={t("Approval groups")} className="card" style={{ padding: 0, overflow: "hidden", marginTop: 18 }}>
      <header style={{ padding: "14px 20px", borderBottom: "1px solid var(--outline-v)", display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        <span style={{ fontSize: 15, fontWeight: 800, color: "var(--on-bg)", flex: 1 }}><i className="ti ti-users-group" aria-hidden="true" style={{ color: BRAND }} /> {t("Rules per group of employees")}</span>
        {options && (
          <label style={{ fontSize: 12.5, display: "flex", alignItems: "center", gap: 6 }}>{t("When a seat is empty")}
            <select className="field-input" aria-label={t("Fallback approver role")} value={state.fallbackTemplate} disabled={state.saving}
              onChange={event => state.saveFallback(event.target.value)} style={{ minWidth: 180 }}>
              <option value="">{t("Company fallback route")}</option>
              {options.roles.map(role => <option key={role.value} value={role.value}>{role.label}</option>)}
            </select>
          </label>
        )}
        <button className="btn btn-primary btn-sm" type="button" onClick={state.openNewGroup} disabled={!options}><i className="ti ti-plus" /> {t("Add group")}</button>
      </header>

      {state.error && <div role="alert" className="alert alert-error" style={{ margin: 16 }}>{state.error}</div>}
      {!state.loading && !state.error && groups.length === 0 && (
        <p style={{ padding: "24px 20px", margin: 0, color: "var(--on-variant)", fontSize: 13 }}>{t("No groups yet: everyone follows the company-wide rules above.")}</p>
      )}

      <ol style={{ listStyle: "none", margin: 0, padding: 0 }}>
        {groups.map(group => (
          <li key={group.id} aria-label={group.name} style={{ padding: "14px 20px", borderBottom: "1px solid var(--outline-v)", opacity: group.is_active ? 1 : 0.55 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
              <span style={{ fontSize: 11, fontWeight: 700, padding: "1px 8px", borderRadius: 999, background: tint(BRAND, 0.12), color: BRAND }}>{group.priority}</span>
              <strong style={{ fontSize: 14, color: "var(--on-bg)" }}>{group.name}</strong>
              {!group.is_active && <span style={{ fontSize: 11, color: "var(--on-variant)" }}>{t("(off)")}</span>}
              <span style={{ fontSize: 12, color: "var(--on-variant)", flex: 1 }}>{describeCriteria(groupToForm(group), options)}</span>
              <button className="btn btn-ghost btn-sm" type="button" aria-label={t("Edit group {name}", { name: group.name })} onClick={() => state.openGroup(group)}><i className="ti ti-edit" /> {t("Who")}</button>
            </div>
            <ul style={{ listStyle: "none", margin: "8px 0 0", padding: 0, display: "grid", gap: 4 }}>
              {workflows.map(workflow => {
                const value = workflow.value as GroupWorkflowType;  // safe: the server lists only its own workflow types
                const text = describeLevels(group.levels[value]);
                return (
                  <li key={workflow.value} style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12.5 }}>
                    <span style={{ flex: "0 0 190px", color: "var(--on-variant)" }}>{t(workflow.label)}</span>
                    <span style={{ flex: 1, color: text ? "var(--on-bg)" : "var(--on-variant)" }}>{text || t("Not set here (next group or company-wide rule)")}</span>
                    <button className="btn btn-ghost btn-sm" type="button" aria-label={t("Edit {workflow} levels for {name}", { workflow: workflow.label, name: group.name })}
                      onClick={() => state.openLevels(group, value)}><i className="ti ti-adjustments" /></button>
                  </li>
                );
              })}
            </ul>
          </li>
        ))}
      </ol>

      {state.groupEdit && options && (
        <ApprovalGroupFormModal edit={state.groupEdit} options={options} saving={state.saving} apiError={state.apiError}
          onChange={state.changeGroup} onSave={state.saveGroup} onClose={state.closeGroup}
          onDelete={() => { const target = groups.find(group => group.id === state.groupEdit?.id); if (target) state.deleteGroup(target); }} />
      )}
      {state.levelsDraft && options && (
        <ApprovalLevelsModal draft={state.levelsDraft} options={options} saving={state.saving} apiError={state.apiError}
          onChange={state.changeLevel} onAdd={state.addLevel} onRemove={state.removeLevel} onSave={state.saveLevels} onClose={state.closeLevels} />
      )}
    </section>
  );
}

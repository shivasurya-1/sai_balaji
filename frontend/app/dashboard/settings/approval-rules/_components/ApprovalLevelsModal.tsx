"use client";

// The levels of one group for one workflow: up to three, in order. Each names who it means (a relationship, a role, a named
// seat or a person) and may be "inform only" - that person is told, nobody waits for them. At most two levels approve.

import RefModal from "@/components/employees/RefModal";
import { useT } from "@/hooks/useI18n";
import { MAX_LEVELS, levelsProblem, targetOf, targetOptions } from "@/lib/approvalGroups";
import type { ApprovalRoutingOptions, GroupLevel, LevelsDraft } from "@/types/approvalGroups";

interface Props {
  draft: LevelsDraft;
  options: ApprovalRoutingOptions;
  saving: boolean;
  apiError: string;
  onChange: (index: number, patch: Partial<GroupLevel>) => void;
  onAdd: () => void;
  onRemove: (index: number) => void;
  onSave: (clearAll?: boolean) => void;
  onClose: () => void;
}

export default function ApprovalLevelsModal({ draft, options, saving, apiError, onChange, onAdd, onRemove, onSave, onClose }: Props) {
  const t = useT();
  const workflowLabel = options.workflows.find(item => item.value === draft.workflow)?.label ?? draft.workflow;
  const problem = levelsProblem(draft.rows);

  return (
    <RefModal
      title={t(workflowLabel)} accent={t("levels")} onClose={onClose} closeDisabled={saving}
      subtitle={t("For the group {name}. An empty seat or role falls back to the fallback approver, so a request never waits on nobody.", { name: draft.groupName })}
      note={(apiError || problem) ? <span role="alert" style={{ color: "var(--crit)" }}>{apiError || t(problem)}</span> : null}
      actions={<>
        <button className="btn btn-ghost" type="button" onClick={() => onSave(true)} disabled={saving}>{t("Remove workflow from group")}</button>
        <button className="btn btn-ghost" type="button" onClick={onClose} disabled={saving}>{t("Cancel")}</button>
        <button className="btn btn-primary" type="button" onClick={() => onSave()} disabled={saving || Boolean(problem)}>{saving ? t("Saving…") : t("Save levels")}</button>
      </>}
    >
      <ol aria-label={t("Levels")} style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 10 }}>
        {draft.rows.map((row, index) => {
          const target = targetOf(row.approver_kind);
          return (
            <li key={row.level} style={{ display: "grid", gridTemplateColumns: "44px 1fr 1fr auto auto", gap: 10, alignItems: "center" }}>
              <strong style={{ color: "var(--brand)" }}>L{row.level}</strong>
              {/* The cast is safe: the select only offers the server's approver kinds. */}
              <select className="field-input" aria-label={t("Level {number} approver", { number: row.level })} value={row.approver_kind}
                onChange={event => onChange(index, { approver_kind: event.target.value as GroupLevel["approver_kind"], approver_user: null, approver_position: null, approver_template: null })}>
                {options.approver_kinds.map(kind => <option key={kind.value} value={kind.value}>{t(kind.label)}</option>)}
              </select>
              {target ? (
                <select className="field-input" aria-label={t("Level {number} who", { number: row.level })} value={row[target] ?? ""}
                  onChange={event => onChange(index, { [target]: event.target.value || null })}>
                  <option value="">{t("— Choose —")}</option>
                  {targetOptions(row.approver_kind, options).map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
                </select>
              ) : <span style={{ fontSize: 12, color: "var(--on-variant)" }}>{t("Found from the employee")}</span>}
              <label className="module-check" style={{ display: "flex", gap: 6, fontSize: 12.5, whiteSpace: "nowrap" }}>
                <input type="checkbox" checked={row.is_inform_only} onChange={event => onChange(index, { is_inform_only: event.target.checked })} />
                <span>{t("Inform only")}</span>
              </label>
              <button className="btn btn-ghost btn-sm" type="button" aria-label={t("Remove level {number}", { number: row.level })} onClick={() => onRemove(index)} disabled={draft.rows.length === 1}>
                <i className="ti ti-x" />
              </button>
            </li>
          );
        })}
      </ol>
      {draft.rows.length < MAX_LEVELS && (
        <button className="btn btn-ghost btn-sm" type="button" onClick={onAdd} style={{ marginTop: 10 }}><i className="ti ti-plus" /> {t("Add level")}</button>
      )}
    </RefModal>
  );
}

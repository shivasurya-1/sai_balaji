"use client";

// Who an approval group covers: its name, the order it is tried in, and the criteria an employee must meet (each one left
// empty matches everybody). Saving and deleting go through useApprovalGroups.

import RefModal from "@/components/employees/RefModal";
import { useT } from "@/hooks/useI18n";
import type { GroupEditState } from "@/hooks/useApprovalGroups";
import type { ApprovalGroupForm, ApprovalRoutingOptions } from "@/types/approvalGroups";
import PickList from "./PickList";

interface Props {
  edit: GroupEditState;
  options: ApprovalRoutingOptions;
  saving: boolean;
  apiError: string;
  onChange: (patch: Partial<ApprovalGroupForm>) => void;
  onSave: () => void;
  onDelete: () => void;
  onClose: () => void;
}

export default function ApprovalGroupFormModal({ edit, options, saving, apiError, onChange, onSave, onDelete, onClose }: Props) {
  const t = useT();
  const { form } = edit;
  const select = (label: string, value: string, choices: { value: string; label: string }[], onPick: (value: string) => void) => (
    <div className="field-group" style={{ margin: 0 }}>
      <label className="field-label">{label}
        <select className="field-input" aria-label={label} value={value} onChange={event => onPick(event.target.value)}>
          {choices.map(choice => <option key={choice.value} value={choice.value}>{t(choice.label)}</option>)}
        </select>
      </label>
    </div>
  );

  return (
    <RefModal
      title={edit.id ? t("Edit") : t("New")} accent={t("approval group")} onClose={onClose} closeDisabled={saving}
      subtitle={t("Groups are tried in priority order; the first one that matches an employee and has levels for the workflow decides.")}
      note={apiError ? <span role="alert" style={{ color: "var(--crit)" }}>{apiError}</span> : null}
      actions={<>
        {edit.id && <button className="btn btn-ghost" type="button" onClick={onDelete} disabled={saving}><i className="ti ti-trash" /> {t("Delete")}</button>}
        <button className="btn btn-ghost" type="button" onClick={onClose} disabled={saving}>{t("Cancel")}</button>
        <button className="btn btn-primary" type="button" onClick={onSave} disabled={saving || !form.name.trim()}>{saving ? t("Saving…") : t("Save group")}</button>
      </>}
    >
      <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 12 }}>
        <div className="field-group" style={{ margin: 0 }}>
          <label className="field-label">{t("Name *")}
            <input className="field-input" value={form.name} onChange={event => onChange({ name: event.target.value })} />
          </label>
        </div>
        <div className="field-group" style={{ margin: 0 }}>
          <label className="field-label">{t("Priority")}
            <input className="field-input" type="number" min={0} value={form.priority} onChange={event => onChange({ priority: Number(event.target.value) || 0 })} />
          </label>
        </div>
      </div>
      <div className="field-group" style={{ margin: "12px 0" }}>
        <label className="field-label">{t("Description")}
          <input className="field-input" value={form.description} onChange={event => onChange({ description: event.target.value })} />
        </label>
      </div>
      {/* The casts below are safe: each select only offers the server's own choices for that field. */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 12, marginBottom: 12 }}>
        {select(t("Branch"), form.branch_kind, options.branch_kinds, value => onChange({ branch_kind: value as ApprovalGroupForm["branch_kind"] }))}
        {select(t("Heads a unit"), form.chief_filter, options.chief_filters, value => onChange({ chief_filter: value as ApprovalGroupForm["chief_filter"] }))}
        {select(t("Site"), form.site_filter, options.site_filters, value => onChange({ site_filter: value as ApprovalGroupForm["site_filter"] }))}
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <PickList label={t("Only these branches")} options={options.branches} values={form.branches} onChange={values => onChange({ branches: values })} emptyHint={t("Any branch")} />
        <PickList label={t("Only these roles")} options={options.roles} values={form.role_templates} onChange={values => onChange({ role_templates: values })} emptyHint={t("Any role")} />
        <PickList label={t("Only these org units (and below)")} options={options.org_units} values={form.org_units} onChange={values => onChange({ org_units: values })} emptyHint={t("Any unit")} />
        {form.site_filter === "listed_sites" && <PickList label={t("Sites")} options={options.sites} values={form.sites} onChange={values => onChange({ sites: values })} emptyHint={t("Pick at least one site")} />}
      </div>
      <label className="module-check" style={{ marginTop: 12, display: "flex", gap: 6 }}>
        <input type="checkbox" checked={form.is_active} onChange={event => onChange({ is_active: event.target.checked })} />
        <span>{t("Active (switch off to let the next group decide)")}</span>
      </label>
    </RefModal>
  );
}

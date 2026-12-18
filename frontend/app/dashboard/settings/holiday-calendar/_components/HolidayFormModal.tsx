"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { useToast } from "@/components/ToastProvider";
import type { Holiday, HolidayFormPayload, HolidayType } from "@/types/holidays";
import Modal from "@/components/Modal";
import SearchableSelect from "@/components/SearchableSelect";
import DateInput from "@/components/shared/DateInput";
import { useFetch } from "@/hooks/useFetch";

interface StateOption { id: number; name: string }

interface BranchOption { id: number; branch_name: string }

// Mirrors _HOLIDAY_NAME_RE enforced server-side in backend/apps/hrms/serializers.py
// (HolidayCreateSerializer.validate_name) — letters, spaces, apostrophes, periods,
// hyphens, and at least one letter (rejects "12345" or "@#$%^&*").
const HOLIDAY_NAME_RE = /^(?=.*[A-Za-z])[A-Za-z .'-]+$/;

function sanitizeHolidayName(value: string): string {
  return value.replace(/[^A-Za-z .'-]/g, "");
}

interface Props {
  mode:     "add" | "edit";
  editing:  Holiday | null;
  branches: BranchOption[];
  onClose:  () => void;
  onSaved:  () => void;
}

const BLANK: HolidayFormPayload = {
  name: "", date: "", holiday_type: "national", is_optional: false,
  description: "", branch: null, state: null, is_active: true,
};

function toForm(h: Holiday): HolidayFormPayload {
  return {
    name: h.name, date: h.date, holiday_type: h.holiday_type, is_optional: h.is_optional,
    description: h.description, branch: h.branch, state: h.state, is_active: h.is_active,
  };
}

const INPUT     = "w-full border border-[var(--outline-v)] rounded-lg px-3 py-2 text-sm text-[var(--on-bg)] bg-[var(--surface)] outline-none transition focus:border-[var(--info)] focus:ring-2 focus:ring-[var(--info)]";
const INPUT_ERR = "w-full border border-[var(--error)] rounded-lg px-3 py-2 text-sm bg-[var(--error-c)] outline-none";

export default function HolidayFormModal({ mode, editing, branches, onClose, onSaved }: Props) {
  const { showToast } = useToast();
  const t = useT();
  const [form, setForm]       = useState<HolidayFormPayload>(editing ? toForm(editing) : BLANK);
  const [errors, setErrors]   = useState<Record<string, string>>({});
  const [saveErr, setSaveErr] = useState("");
  const [saving, setSaving]   = useState(false);
  const { data: states } = useFetch<StateOption[]>(API.branches.states, { cache: true });

  function setField<K extends keyof HolidayFormPayload>(key: K, value: HolidayFormPayload[K]) {
    setErrors(prev => { const n = { ...prev }; delete n[key]; return n; });
    setForm(prev => ({ ...prev, [key]: value }));
  }

  function validate() {
    const e: Record<string, string> = {};
    const name = form.name.trim();
    if (!name) e.name = t("Holiday name is required.");
    else if (!HOLIDAY_NAME_RE.test(name)) e.name = t("Holiday name can only contain letters, spaces, apostrophes, periods, and hyphens — not just numbers or symbols.");
    if (!form.date) e.date = t("Date is required.");
    setErrors(e);
    return Object.keys(e).length === 0;
  }

  async function save() {
    if (!validate()) return;
    setSaving(true);
    setSaveErr("");
    try {
      const res = mode === "add"
        ? await clientApi.post<{ message: string }>(API.leave.holidays, form)
        : await clientApi.patch<{ message: string }>(API.leave.holidayDetail(editing!.id), form);
      showToast(res.data.message, "success");
      onSaved();
      onClose();
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { message?: string } } })?.response?.data?.message ?? t("Failed to save holiday.");
      setSaveErr(msg);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      title={mode === "add" ? t("Add Holiday") : t("Edit: {name}", { name: editing?.name ?? "" })}
      onClose={onClose}
      closeDisabled={saving}
      maxWidth={500}
      scrollBody
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose} disabled={saving}>{t("Cancel")}</button>
          <button className="btn btn-filled" onClick={save} disabled={saving}>
            {saving ? <><i className="ti ti-loader-2 animate-spin" /> {t("Saving…")}</> : mode === "add" ? t("Add Holiday") : t("Save Changes")}
          </button>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        {saveErr && (
          <div className="text-xs text-[var(--error)] bg-[var(--error-c)] border border-[var(--error)] rounded-lg px-3 py-2 flex items-center gap-1.5">
            <i className="ti ti-alert-circle" /> {saveErr}
          </div>
        )}
        <div>
          <label className="block text-xs font-semibold text-[var(--on-variant)] mb-1.5">{t("Holiday Name *")}</label>
          <input className={errors.name ? INPUT_ERR : INPUT} value={form.name}
            onChange={e => setField("name", sanitizeHolidayName(e.target.value))} placeholder={t("e.g. Independence Day")} autoFocus maxLength={80} />
          {errors.name && <p className="text-xs text-[var(--error)] mt-1">{errors.name}</p>}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-[var(--on-variant)] mb-1.5">{t("Date *")}</label>
            <DateInput className={errors.date ? INPUT_ERR : INPUT} value={form.date} onChange={isoDate => setField("date", isoDate)} />
            {errors.date && <p className="text-xs text-[var(--error)] mt-1">{errors.date}</p>}
          </div>
          <div>
            <label className="block text-xs font-semibold text-[var(--on-variant)] mb-1.5">{t("Type")}</label>
            <select className={`${INPUT} field-select`} value={form.holiday_type} onChange={e => setField("holiday_type", e.target.value as HolidayType)}>
              <option value="national">{t("National")}</option>
              <option value="regional">{t("Regional")}</option>
              <option value="company">{t("Company")}</option>
            </select>
          </div>
        </div>
        <div>
          <label className="block text-xs font-semibold text-[var(--on-variant)] mb-1.5">{t("Applicable Branch")}</label>
          <SearchableSelect
            inputClassName={`${INPUT} border-solid`} // a <button>, whose border the base style removes
            value={form.branch === null ? "" : String(form.branch)}
            onChange={v => { setField("branch", v === "" ? null : Number(v)); if (v !== "") setField("state", null); }}
            placeholder={t("All Branches")}
            options={branches.map(b => ({ value: String(b.id), label: b.branch_name }))}
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-[var(--on-variant)] mb-1.5">{t("Or a whole state")}</label>
          <select className={`${INPUT} field-select`} value={form.state === null ? "" : String(form.state)}
            onChange={e => { setField("state", e.target.value === "" ? null : Number(e.target.value)); if (e.target.value !== "") setField("branch", null); }}>
            <option value="">{t("Not state-specific")}</option>
            {(states ?? []).map(state => <option key={state.id} value={state.id}>{state.name}</option>)}
          </select>
          <span className="text-[11px] text-[var(--on-variant)]">{t("A state holiday applies to every branch in that state.")}</span>
        </div>
        <div>
          <label className="block text-xs font-semibold text-[var(--on-variant)] mb-1.5">{t("Description")}</label>
          <textarea className={INPUT} rows={2} value={form.description}
            onChange={e => setField("description", e.target.value)} placeholder={t("Optional notes")} />
        </div>
        <div className="flex items-center gap-6">
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input type="checkbox" checked={form.is_optional} onChange={e => setField("is_optional", e.target.checked)}
              className="w-4 h-4 rounded border-[var(--outline-v)] text-[var(--info)]" />
            <span className="text-sm text-[var(--on-bg)]">{t("Optional holiday")}</span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input type="checkbox" checked={form.is_active} onChange={e => setField("is_active", e.target.checked)}
              className="w-4 h-4 rounded border-[var(--outline-v)] text-[var(--info)]" />
            <span className="text-sm text-[var(--on-bg)]">{t("Active")}</span>
          </label>
        </div>
      </div>
    </Modal>
  );
}

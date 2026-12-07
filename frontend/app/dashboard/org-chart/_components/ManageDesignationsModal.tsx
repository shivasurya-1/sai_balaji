"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useFetch } from "@/hooks/useFetch";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";

interface DesignationRow {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
}

interface Props {
  canEdit: boolean;
  onClose: () => void;
}

export default function ManageDesignationsModal({ canEdit, onClose }: Props) {
  const t = useT();
  const { data: rows, loading, refetch } = useFetch<DesignationRow[]>(API.orgStructure.designations.list);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");

  async function addDesignation() {
    if (!name.trim()) {
      setErr(t("Enter a designation name."));
      return;
    }
    setBusy(true);
    setErr(null);
    try {
      await clientApi.post(API.orgStructure.designations.list, {
        name: name.trim(),
        ...(code.trim() ? { code: code.trim().toUpperCase() } : {}),
      });
      setName("");
      setCode("");
      refetch();
    } catch (e: unknown) {
      setErr((e as { message?: string })?.message || t("Could not add designation."));
    } finally {
      setBusy(false);
    }
  }

  async function saveRename(row: DesignationRow) {
    if (!editName.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await clientApi.patch(API.orgStructure.designations.detail(row.id), { name: editName.trim() });
      setEditingId(null);
      refetch();
    } catch (e: unknown) {
      setErr((e as { message?: string })?.message || t("Could not update designation."));
    } finally {
      setBusy(false);
    }
  }

  async function toggleActive(row: DesignationRow) {
    setBusy(true);
    setErr(null);
    try {
      await clientApi.patch(API.orgStructure.designations.detail(row.id), { is_active: !row.is_active });
      refetch();
    } catch (e: unknown) {
      setErr((e as { message?: string })?.message || t("Could not update designation status."));
    } finally {
      setBusy(false);
    }
  }

  const list = rows ?? [];

  return (
    <Modal
      title={<><i className="ti ti-award" style={{ marginRight: 8 }} />{t("Master Designations")}</>}
      onClose={onClose}
      maxWidth={560}
      footer={<button type="button" className="btn btn-ghost" onClick={onClose}>{t("Close")}</button>}
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <p style={{ margin: 0, fontSize: 13, color: "var(--on-variant)" }}>
          {t("Maintain the company-wide master list of designations used across branches, sites, and salary structures.")}
        </p>

        {err && <div className="alert alert-error" style={{ marginBottom: 0 }}><i className="ti ti-alert-circle" /><span>{err}</span></div>}

        {canEdit && (
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <input
              type="text"
              className="field-input"
              style={{ flex: 1, minWidth: 180 }}
              placeholder={t("Designation name (e.g. Site Engineer)")}
              value={name}
              onChange={e => setName(e.target.value)}
            />
            <input
              type="text"
              className="field-input"
              style={{ width: 140 }}
              placeholder={t("Code (optional)")}
              value={code}
              onChange={e => setCode(e.target.value)}
            />
            <button type="button" className="btn btn-filled" disabled={busy} onClick={addDesignation}>
              <i className="ti ti-plus" /> {t("Add")}
            </button>
          </div>
        )}

        <div style={{ maxHeight: 320, overflowY: "auto", border: "1px solid var(--outline-v)", borderRadius: "var(--radius)" }}>
          {loading ? (
            <div style={{ padding: 20, textAlign: "center", fontSize: 13, color: "var(--on-variant)" }}>{t("Loading…")}</div>
          ) : list.length === 0 ? (
            <div style={{ padding: 20, textAlign: "center", fontSize: 13, color: "var(--on-variant)" }}>{t("No designations added yet.")}</div>
          ) : (
            <div className="divide-y divide-[var(--outline-v)]">
              {list.map(row => (
                <div key={row.id} style={{ padding: "10px 14px", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    {editingId === row.id ? (
                      <div style={{ display: "flex", gap: 6 }}>
                        <input type="text" className="field-input" value={editName} onChange={e => setEditName(e.target.value)} />
                        <button type="button" className="btn btn-filled btn-sm" disabled={busy} onClick={() => saveRename(row)}>{t("Save")}</button>
                        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditingId(null)}>{t("Cancel")}</button>
                      </div>
                    ) : (
                      <>
                        <div style={{ fontWeight: 600, fontSize: 13, color: "var(--on-bg)" }}>
                          {row.name} <span style={{ fontWeight: 400, color: "var(--on-variant)", fontSize: 11.5 }}>({row.code})</span>
                        </div>
                        <div style={{ fontSize: 11.5, color: "var(--on-variant)" }}>{row.is_active ? t("Active") : t("Inactive")}</div>
                      </>
                    )}
                  </div>
                  {canEdit && editingId !== row.id && (
                    <div style={{ display: "flex", gap: 6 }}>
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setEditingId(row.id); setEditName(row.name); }}>
                        {t("Rename")}
                      </button>
                      <button type="button" className="btn btn-ghost btn-sm" disabled={busy} onClick={() => toggleActive(row)}>
                        {row.is_active ? t("Deactivate") : t("Activate")}
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </Modal>
  );
}

"use client";

import { useState } from "react";
import Modal from "@/components/Modal";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import type { RegionObj } from "./_data";

interface Props {
  regions: RegionObj[];
  onClose: () => void;
  onChanged: () => void;
}

export default function RegionsModal({ regions, onClose, onChanged }: Props) {
  const t = useT();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editName, setEditName] = useState("");

  async function addRegion() {
    if (!code.trim() || !name.trim()) {
      setErr(t("Enter both region code and name."));
      return;
    }
    setBusy(true);
    setErr(null);
    try {
      await clientApi.post(API.regions.list, { code: code.trim().toUpperCase(), name: name.trim() });
      setCode("");
      setName("");
      onChanged();
    } catch (e: unknown) {
      setErr((e as { message?: string })?.message || t("Could not add region."));
    } finally {
      setBusy(false);
    }
  }

  async function saveRename(region: RegionObj) {
    if (!editName.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await clientApi.patch(API.regions.detail(String(region.id)), { name: editName.trim() });
      setEditingId(null);
      onChanged();
    } catch (e: unknown) {
      setErr((e as { message?: string })?.message || t("Could not update region."));
    } finally {
      setBusy(false);
    }
  }

  async function toggleActive(region: RegionObj) {
    setBusy(true);
    setErr(null);
    try {
      await clientApi.patch(API.regions.detail(String(region.id)), { is_active: !region.is_active });
      onChanged();
    } catch (e: unknown) {
      setErr((e as { message?: string })?.message || t("Could not update region status."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      title={<><i className="ti ti-map-2" style={{ marginRight: 8 }} />{t("Manage Regions")}</>}
      onClose={onClose}
      maxWidth={560}
      footer={<button type="button" className="btn btn-ghost" onClick={onClose}>{t("Close")}</button>}
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
        <p style={{ margin: 0, fontSize: 13, color: "var(--on-variant)" }}>
          {t("Group Company Codes under regions (Head Office → Region → Branch) so Regional Admins see all branches in their region.")}
        </p>

        {err && <div className="alert alert-error" style={{ marginBottom: 0 }}><i className="ti ti-alert-circle" /><span>{err}</span></div>}

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <input
            type="text"
            className="field-input"
            style={{ width: 130 }}
            placeholder={t("Code (e.g. SOUTH)")}
            value={code}
            onChange={e => setCode(e.target.value)}
            maxLength={30}
          />
          <input
            type="text"
            className="field-input"
            style={{ flex: 1, minWidth: 180 }}
            placeholder={t("Region name (e.g. South Region)")}
            value={name}
            onChange={e => setName(e.target.value)}
            maxLength={100}
          />
          <button type="button" className="btn btn-filled" disabled={busy} onClick={addRegion}>
            <i className="ti ti-plus" /> {t("Add")}
          </button>
        </div>

        <div style={{ border: "1px solid var(--outline-v)", borderRadius: "var(--radius)", overflow: "hidden" }}>
          {regions.length === 0 ? (
            <div style={{ padding: 20, textAlign: "center", fontSize: 13, color: "var(--on-variant)" }}>
              {t("No regions added yet.")}
            </div>
          ) : (
            <div className="divide-y divide-[var(--outline-v)]">
              {regions.map(region => (
                <div key={region.id} style={{ padding: "10px 14px", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    {editingId === region.id ? (
                      <div style={{ display: "flex", gap: 6 }}>
                        <input
                          type="text"
                          className="field-input"
                          value={editName}
                          onChange={e => setEditName(e.target.value)}
                        />
                        <button type="button" className="btn btn-filled btn-sm" disabled={busy} onClick={() => saveRename(region)}>{t("Save")}</button>
                        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditingId(null)}>{t("Cancel")}</button>
                      </div>
                    ) : (
                      <>
                        <div style={{ fontWeight: 600, fontSize: 13, color: "var(--on-bg)" }}>
                          {region.name} <span style={{ fontWeight: 400, color: "var(--on-variant)", fontSize: 12 }}>({region.code})</span>
                        </div>
                        <div style={{ fontSize: 11.5, color: "var(--on-variant)" }}>
                          {t("{count} branch(es)", { count: region.branch_count ?? 0 })} · {region.is_active ? t("Active") : t("Inactive")}
                        </div>
                      </>
                    )}
                  </div>
                  {editingId !== region.id && (
                    <div style={{ display: "flex", gap: 6 }}>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => { setEditingId(region.id); setEditName(region.name); }}
                      >
                        {t("Rename")}
                      </button>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        disabled={busy}
                        onClick={() => toggleActive(region)}
                      >
                        {region.is_active ? t("Deactivate") : t("Activate")}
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

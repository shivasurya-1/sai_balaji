"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import { usePermission } from "@/hooks/usePermission";
import { savePunchLocations, usePunchLocations } from "@/hooks/usePunchLocations";
import type { PunchLocationMatch } from "@/types/devices";
import { Row, SectionCard } from "./EmployeeDrawerParts";
import PunchLocationsEditor from "./PunchLocationsEditor";

const MATCH_LABEL: Record<PunchLocationMatch, string> = {
  master_branch: "Master branch", site_assignment: "Current site", punch_location: "Extra location",
};

/** HR's "Punch locations" on an employee record: the master branch, the extra branches/sites where the person may also
 *  punch, and the biometric devices that take their punches (with whether their thumb is registered there). */
export default function PunchLocationsSection({ employeeUuid }: { employeeUuid: string }) {
  const t = useT();
  const canEdit = usePermission("employees.edit");
  const { data, loading, error, refetch } = usePunchLocations(employeeUuid);
  const [editing, setEditing] = useState(false);

  if (loading && !data) return <SectionCard icon="ti-fingerprint" title={t("Punch locations")}><Row label={t("Status")} value={t("Loading…")} /></SectionCard>;
  if (error || !data) return null;   // no permission, or the employee is outside this user's scope

  async function save(branchIds: number[], projectIds: string[]) {
    await savePunchLocations(employeeUuid, branchIds, projectIds);
    setEditing(false);
    refetch();
  }

  const extras = data.locations.map(location => (location.code ? `${location.name} (${location.code})` : location.name)).join(", ");
  return (
    <SectionCard icon="ti-fingerprint" title={t("Punch locations")} list={!editing}>
      {editing ? (
        <PunchLocationsEditor locations={data.locations} masterBranchId={data.master_branch.id} onSave={save} onCancel={() => setEditing(false)} />
      ) : (
        <>
          <Row label={t("Master branch")} value={data.master_branch.name} />
          <Row label={t("Also punches at")} value={extras || t("Nowhere else")} />
          <Row
            label={t("Devices")}
            valueNode={data.devices.length === 0 ? t("None") : (
              <span style={{ display: "flex", flexDirection: "column", gap: 2 }}>
                {data.devices.map(device => (
                  <span key={device.id}>
                    {device.name} · {device.location} · {t(MATCH_LABEL[device.match])} · {device.is_enrolled ? t("thumb registered") : t("thumb not registered")}
                  </span>
                ))}
              </span>
            )}
          />
          {canEdit && <button type="button" className="btn btn-ghost" style={{ marginTop: 8 }} onClick={() => setEditing(true)}>{t("Edit punch locations")}</button>}
        </>
      )}
    </SectionCard>
  );
}

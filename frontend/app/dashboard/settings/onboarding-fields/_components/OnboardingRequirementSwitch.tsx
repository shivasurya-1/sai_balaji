"use client";

import { useState } from "react";
import { useT } from "@/hooks/useI18n";
import clientApi from "@/lib/clientApi";
import { API } from "@/lib/api/endpoints";
import { useFetch } from "@/hooks/useFetch";
import type { OnboardingRequirementSettings } from "@/types/onboardingFieldConfig";

type RequirementKey = "annual_ctc_required" | "education_entry_required";

interface Props {
  setting: RequirementKey;
  label: string;
  description: string;
  canEdit: boolean;
}

/** One on/off rule from Settings → Onboarding fields (backend OnboardingRequirementSettings), saved as soon as it is
 *  ticked. The Hire wizard, self-onboarding and HR onboarding all read it. */
export default function OnboardingRequirementSwitch({ setting, label, description, canEdit }: Props) {
  const t = useT();
  const { data, loading, error, refetch } = useFetch<OnboardingRequirementSettings>(API.onboarding.requirements);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  async function change(value: boolean) {
    setIsSaving(true);
    setSaveError(null);
    try {
      await clientApi.patch(API.onboarding.requirements, { [setting]: value });
      refetch();
    } catch (err: unknown) {
      setSaveError((err as { message?: string })?.message ?? t("Failed to update the setting."));
    } finally {
      setIsSaving(false);
    }
  }

  const checkboxId = `onboarding-requirement-${setting}`;
  return (
    <div style={{ padding: "14px 16px", border: "1px solid var(--outline-v)", borderRadius: 10, marginBottom: 16 }}>
      <div style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
        <input
          id={checkboxId}
          type="checkbox"
          checked={data?.[setting] ?? false}
          disabled={!canEdit || loading || isSaving || !data}
          onChange={event => change(event.target.checked)}
          style={{ marginTop: 3 }}
        />
        <label htmlFor={checkboxId} style={{ cursor: canEdit ? "pointer" : "default" }}>
          <div style={{ fontWeight: 600, fontSize: 13 }}>{label}</div>
          <div style={{ fontSize: 12, color: "var(--on-variant)", marginTop: 2 }}>{description}</div>
        </label>
      </div>
      {(error || saveError) && <div style={{ marginTop: 8, color: "var(--error)", fontSize: 12.5 }}>{saveError ?? error}</div>}
    </div>
  );
}

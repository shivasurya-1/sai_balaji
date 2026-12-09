import { useFetch } from "@/hooks/useFetch";
import { API } from "@/lib/api/endpoints";
import { DEFAULT_ONBOARDING_REQUIREMENTS } from "@/lib/onboardingRequirements";
import type { OnboardingRequirementSettings } from "@/types/onboardingFieldConfig";

/** Settings → Onboarding fields switches (CTC required at hire, at least one qualification required). Until they load,
 *  or if they can't, a fresh installation's defaults apply; the server checks the real values either way. */
export function useOnboardingRequirements(): OnboardingRequirementSettings {
  const { data } = useFetch<OnboardingRequirementSettings>(API.onboarding.requirements);
  return data && typeof data.annual_ctc_required === "boolean" ? data : DEFAULT_ONBOARDING_REQUIREMENTS;
}

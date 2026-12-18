import { describe, expect, it } from "vitest";
import { buildNav, isSection, workspaceNav } from "./navConfig";
import { SETTINGS_ITEMS, allowedSettings } from "@/app/dashboard/settings/_components/settingsItems";
import type { ModuleCode } from "@/types/modules";

const ids = (permissions: string[], isOn?: (code: ModuleCode) => boolean) =>
  buildNav(permissions, isOn).filter(entry => !isSection(entry)).map(entry => ("id" in entry ? entry.id : ""));

describe("pages of switched-off modules (Settings > Modules)", () => {
  const permissions = ["expenses.view", "referrals.view", "leave.view"];

  it("are listed while the module is on", () => {
    expect(ids(permissions)).toEqual(expect.arrayContaining(["expenses", "referrals", "leave"]));
  });

  it("are left out of the menu and the workspace bar while the module is off", () => {
    const allOff = () => false;
    expect(ids(permissions, allOff)).not.toContain("expenses");
    expect(ids(permissions, allOff)).not.toContain("referrals");
    expect(ids(permissions, allOff)).toContain("leave");
    const bar = workspaceNav(["expenses.view", "employees.view"], allOff).bar;
    expect(JSON.stringify(bar)).not.toContain("/dashboard/expenses");
  });

  it("drop out of the Settings landing too, which also offers the Modules page itself", () => {
    const offReferrals = (code: ModuleCode) => code !== "referrals";
    const settingIds = allowedSettings(SETTINGS_ITEMS, ["settings.view"], false, offReferrals).map(item => item.id);
    expect(settingIds).toContain("optional-modules");
    expect(settingIds).not.toContain("referral-rules");
    expect(allowedSettings(SETTINGS_ITEMS, ["settings.view"], false).map(item => item.id)).toContain("referral-rules");
  });
});

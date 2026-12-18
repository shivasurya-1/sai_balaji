import { describe, expect, it } from "vitest";
import { pfChoiceFromMode, pfModeFromChoice } from "./pfChoice";

describe("PF Yes/No questions", () => {
  it("PF DEBIT MAXIMUM = Yes means employee PF on the full Basic", () => {
    expect(pfModeFromChoice({ applicable: true, fullBasic: true }, "branch")).toBe("employee_actual");
    expect(pfChoiceFromMode("employee_actual")).toEqual({ applicable: true, fullBasic: true });
  });

  it("No keeps PF under the ceiling, and keeps a branch setting as it is", () => {
    expect(pfModeFromChoice({ applicable: true, fullBasic: false }, "employee_actual")).toBe("capped");
    expect(pfModeFromChoice({ applicable: true, fullBasic: false }, "branch")).toBe("branch");
  });

  it("PF STATUS = No means no PF, and both_actual survives an unchanged Yes", () => {
    expect(pfModeFromChoice({ applicable: false, fullBasic: true }, "capped")).toBe("not_applicable");
    expect(pfModeFromChoice({ applicable: true, fullBasic: true }, "both_actual")).toBe("both_actual");
  });
});

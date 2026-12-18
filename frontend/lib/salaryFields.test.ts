import { describe, expect, it } from "vitest"
import {
  annualFromMonthly, monthlyCtcError, monthlyCtcFromSavedDraft, monthlyFromAnnual, parseMonthlyCtc, salaryFieldsFromRecord,
  salaryPreviewBody, salarySavePayload,
} from "./salaryFields"

describe("monthly CTC helpers", () => {
  it("converts between the stored annual figure and the monthly one that is entered", () => {
    expect(monthlyFromAnnual("180000.00")).toBe("15000")
    expect(monthlyFromAnnual("")).toBe("")
    expect(monthlyFromAnnual(null)).toBe("")
    expect(annualFromMonthly("15000")).toBe(180000)
    expect(annualFromMonthly("abc")).toBe(0)
  })

  it("accepts only a positive number", () => {
    expect(parseMonthlyCtc("15000")).toBe(15000)
    for (const text of ["", " ", "0", "-5", "abc"]) expect(parseMonthlyCtc(text)).toBeNull()
    expect(monthlyCtcError("", true)).toMatch(/Enter the monthly CTC/)
    expect(monthlyCtcError("", false)).toBeNull()
    expect(monthlyCtcError("0", false)).toMatch(/greater than 0/)
    expect(monthlyCtcError("15000", true)).toBeNull()
  })

  it("starts from the record in force", () => {
    const fields = salaryFieldsFromRecord({ annual_ctc: "180000.00", salary_structure: "s1", pf_mode: "employee_actual", esi_mode: "not_applicable", performance_hold: true })
    expect(fields).toEqual({ monthlyCtc: "15000", salaryStructure: "s1", pfMode: "employee_actual", esiMode: "not_applicable", performanceHold: true })
    expect(salaryFieldsFromRecord(null).pfMode).toBe("branch")
  })

  it("saves monthly_ctc and previews only with a valid amount", () => {
    const fields = { monthlyCtc: "15000", salaryStructure: "", pfMode: "capped" as const, esiMode: "state" as const, performanceHold: false }
    expect(salarySavePayload(fields)).toEqual({ monthly_ctc: "15000", salary_structure: null, pf_mode: "capped", esi_mode: "state", performance_hold: false })
    expect(salaryPreviewBody(fields, { employee: "E1226001" })).toEqual({ monthly_ctc: "15000", pf_mode: "capped", esi_mode: "state", performance_hold: false, employee: "E1226001" })
    expect(salaryPreviewBody({ ...fields, monthlyCtc: "" }, {})).toBeNull()
  })

  it("reads older hire drafts that only held an annual CTC", () => {
    expect(monthlyCtcFromSavedDraft({ monthly_ctc: "20000", annual_ctc: "600000" })).toBe("20000")
    expect(monthlyCtcFromSavedDraft({ annual_ctc: "600000" })).toBe("50000")
    expect(monthlyCtcFromSavedDraft({})).toBe("")
  })
})

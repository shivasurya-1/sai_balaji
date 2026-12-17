import { describe, expect, it } from "vitest"
import { dueText, emptyPromise, promiseDueDate, promisesProblem } from "./joiningPromise"
import type { PromiseEntry } from "@/types/joiningPromise"

const raise: PromiseEntry = { id: "a", kind: "pay_rise", details: "Raise to 30,000", months: "6" }

describe("joining promises", () => {
  it("counts months from the joining date, ending a short month on its last day", () => {
    expect(promiseDueDate("2026-12-18", "6")).toBe("2027-06-18")
    expect(promiseDueDate("2026-08-31", "6")).toBe("2027-02-28")
    expect(promiseDueDate("2026-12-01", "12")).toBe("2027-12-01")
    expect(promiseDueDate("", "6")).toBe("")
    expect(promiseDueDate("2026-12-18", "")).toBe("")
  })
  it("accepts a complete promise and ignores an untouched card", () => {
    expect(promisesProblem([raise, emptyPromise("b")])).toBeNull()
  })
  it("says what is missing, and in which promise", () => {
    expect(promisesProblem([{ ...raise, kind: "" }])).toContain("kind of promise")
    expect(promisesProblem([{ ...raise, details: " " }])).toContain("what was promised")
    for (const months of ["", "0", "61", "1.5", "-6"]) expect(promisesProblem([{ ...raise, months }])).toContain("how many months")
    expect(promisesProblem([raise, { ...raise, months: "" }])).toMatch(/^Promise 2: /)
  })
  it("says when it is due in words", () => {
    expect([10, 1, 0, -1, -3].map(dueText)).toEqual(["Due in 10 days", "Due tomorrow", "Due today", "1 day overdue", "3 days overdue"])
  })
})

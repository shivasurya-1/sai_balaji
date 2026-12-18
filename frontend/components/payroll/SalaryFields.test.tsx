// @vitest-environment jsdom
import { useState } from "react"
import { afterEach, describe, expect, it } from "vitest"
import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import SalaryFields from "./SalaryFields"
import SalaryPreviewBox from "./SalaryPreviewBox"
import { EMPTY_SALARY_FIELDS } from "@/lib/salaryFields"
import type { SalaryFieldValues, SalaryPreview } from "@/types/salarySetup"

afterEach(cleanup)

let latest: SalaryFieldValues = EMPTY_SALARY_FIELDS
function Harness({ initial = EMPTY_SALARY_FIELDS }: { initial?: SalaryFieldValues }) {
  const [value, setValue] = useState(initial)
  const change = (next: SalaryFieldValues) => { latest = next; setValue(next) }
  return <SalaryFields value={value} onChange={change} structures={[{ id: "ho", name: "Head Office", is_default: true }]} showPerformanceHold />
}

describe("SalaryFields", () => {
  it("takes a monthly CTC and shows the annual figure read-only", () => {
    render(<Harness />)
    fireEvent.change(screen.getByLabelText(/Monthly CTC/), { target: { value: "15000" } })
    expect(latest.monthlyCtc).toBe("15000")
    expect(screen.getByText(/Annual CTC ₹1,80,000/)).toBeTruthy()
    expect(screen.queryByLabelText(/Annual/)).toBeNull()
  })

  it("maps the PF questions onto the PF mode", () => {
    render(<Harness />)
    fireEvent.change(screen.getByLabelText("PF on full Basic (PF debit maximum)"), { target: { value: "yes" } })
    expect(latest.pfMode).toBe("employee_actual")
    fireEvent.change(screen.getByLabelText("PF applicable"), { target: { value: "no" } })
    expect(latest.pfMode).toBe("not_applicable")
    expect(screen.queryByLabelText("PF on full Basic (PF debit maximum)")).toBeNull()
    fireEvent.change(screen.getByLabelText("ESI"), { target: { value: "not_applicable" } })
    expect(latest.esiMode).toBe("not_applicable")
  })

  it("shows a CTC problem beside the field", () => {
    render(<SalaryFields value={EMPTY_SALARY_FIELDS} onChange={() => undefined} structures={[]} ctcError="Enter the monthly CTC." />)
    expect(screen.getByRole("alert").textContent).toBe("Enter the monthly CTC.")
  })
})

const PREVIEW: SalaryPreview = {
  monthly_ctc: 15000, annual_ctc: 180000, salary_structure: "ho", structure_name: "Head Office", gross: 13581, basic: 8149,
  components: [], employer_pf: 978, employer_esi: 442, employee_pf: 978, employee_esi: 102, pt: 0, lwf: 0,
  other_deductions: {}, total_deductions: 1080, net_pay: 12501,
}

describe("SalaryPreviewBox", () => {
  it("shows only Gross, Basic, PF, ESI, PT and the take-home", () => {
    render(<SalaryPreviewBox state={{ preview: PREVIEW, isLoading: false, error: null }} />)
    const text = screen.getByTestId("salary-preview").textContent ?? ""
    for (const part of ["Gross ₹13,581", "Basic ₹8,149", "PF ₹978", "ESI ₹102", "PT ₹0", "Take-home ₹12,501"]) expect(text).toContain(part)
    expect(text).not.toContain("442")
  })

  it("shows the server's message when the pay cannot be worked out, and nothing without a CTC", () => {
    const { rerender, container } = render(<SalaryPreviewBox state={{ preview: null, isLoading: false, error: "No salary structure applies." }} />)
    expect(screen.getByRole("alert").textContent).toContain("No salary structure applies.")
    rerender(<SalaryPreviewBox state={{ preview: null, isLoading: false, error: null }} />)
    expect(container.textContent).toBe("")
  })
})

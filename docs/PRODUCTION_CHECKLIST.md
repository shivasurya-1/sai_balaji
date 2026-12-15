# Sai Balaji HRMS – Production Cross-Check Checklist

Source: *Sai Balaji HRMS – Requirements Document* (28 Nov 2026).
Use this list against the **production** environment (https://aira.nxsys.in). This is a manual check for people; automated agents and the pentester do not write to or test production (see CLAUDE.md §13). Tick each box only after checking it live, and note the date, tester and evidence (screenshot / record ID) next to the item or in the sign-off table at the end.

Legend: `[ ]` not checked · `[x]` pass · `[!]` fail (log a defect)

Before starting:

- [ ] Use dedicated test users in production for each of the 8 roles (no real employee logins).
- [ ] Agree how test records (leave, punches, loans, payslip requests) will be cleaned up or marked afterwards.
- [ ] Do **not** run a live payroll for real employees as a test; use a test employee or a preview / dry run.

---

## 1. Platform & environment

- [ ] Web app loads over HTTPS with a valid certificate on the production domain.
- [ ] Android app installed from the store build (not debug) points at production API.
- [ ] iOS app installed from the store / TestFlight production build points at production API.
- [ ] Database is the production database (not staging); backups are scheduled and a restore has been tested.
- [ ] Error logging / monitoring is active for backend, web and mobile.
- [ ] Biometric device sync service is running against production.

## 2. Roles & access (Section 2)

Log in as each role and confirm what it **can** and **cannot** do.

| # | Role | Must be able to | Must be blocked from | ✓ |
|---|------|-----------------|----------------------|---|
| 2.1 | SuperAdmin | All modules, all branches; final approval on promotions & documents | — | [ ] |
| 2.2 | Admin | Manage HR & branches; approve promotions & documents; grant comp off to an individual | Overriding SuperAdmin settings | [ ] |
| 2.3 | Management | View company-wide reports | Day-to-day HR data entry | [ ] |
| 2.4 | Head Office HR | 2nd-level leave approval, regularization, expenses, promotions (raise), state-wise holidays, payroll, team calendar | — | [ ] |
| 2.5 | Regional Admin | View branch data & reports for all branches in own region | Payroll, approvals, any edits | [ ] |
| 2.6 | Branch Admin | Branch leave management; 1st-level document approval; view holidays | Payroll; editing holidays | [ ] |
| 2.7 | Project Manager | 1st-level leave approval; team calendar | Payroll; holidays | [ ] |
| 2.8 | Employee | Punch in, apply leave, request payslip, view own data | Team calendar; viewing/downloading payslip directly | [ ] |

- [ ] Blocked actions are blocked at the **API**, not only hidden in the UI (try the direct URL / API call as a lower role).
- [ ] SuperAdmin can change access rights per role, and the change takes effect.
- [ ] Data scoping: Branch Admin sees only own branch; Regional Admin only own region; PM only own team.
- [ ] Audit trail records **who** and **when** for every approval and edit (spot-check 3 different actions).

## 3. Organization setup (3.1)

- [ ] Org tree exists: Head Office → regions → branches → projects, matching the client's real structure.
- [ ] Designation master list is complete.
- [ ] Every active employee has branch, project, designation and reporting manager filled (run a report for blanks).

## 4. Projects & site workforce (3.2)

- [ ] Add a project with name, site location, branch, start/end date, project manager.
- [ ] Geofence is set on every live project site (no site missing coordinates / radius).
- [ ] Each site's biometric device is mapped to the correct project.
- [ ] Assign workforce to a site – one by one **and** in bulk.
- [ ] Transfer an employee between sites with an effective date; history is kept and visible.
- [ ] Headcount and employee list per project site are correct.
- [ ] Shifts, attendance and leave approvals follow the employee's **current** project after a transfer.

## 5. Employee onboarding (3.3)

- [ ] Personal, job, bank, PF/ESI and document details can be captured at joining.
- [ ] New joiner is automatically marked on probation for **200 days**; probation end date is correct.
- [ ] Joining documents upload and go through Branch Admin → Admin → SuperAdmin approval.
- [ ] Phone number registered → employee can log into the mobile app with OTP.
- [ ] Thumb enrolled on the biometric device → punches appear against the right employee.

## 6. Attendance (3.4, 4.1, 4.2)

- [ ] Biometric punches are pulled **automatically** from devices (check latency: punch → visible in app).
- [ ] Mobile punch-in **inside** geofence radius succeeds.
- [ ] Mobile punch-in **outside** radius is rejected with a clear message.
- [ ] Mock/fake GPS location is detected or rejected (if in scope).
- [ ] Attendance cycle is **21st → 20th** (e.g. March payroll = 21 Feb – 20 Mar).
- [ ] Sunday is a weekly off by default.
- [ ] Sunday work with punches between **9:00 AM and 1:00 PM** counts as a **full day**.
- [ ] Regularization request (missed / wrong punch) routes to **Head Office HR** and updates attendance on approval.
- [ ] Biometric data retention: records are deleted **1 year** after employee exit or device cancellation (check the scheduled job is enabled and its last run).

## 7. Shifts (3.5)

- [ ] Create project-wise shifts with start and end times.
- [ ] Shift availability shows who is free.
- [ ] Assign employees to shifts by project.

## 8. Leave management (3.6, 4.3, 4.4)

| # | Scenario | Expected | ✓ |
|---|----------|----------|---|
| 8.1 | Employee on probation applies for leave | Blocked; absence = LOP | [ ] |
| 8.2 | Employee completes probation | 12 CL / year credited | [ ] |
| 8.3 | Emergency leave taken | Paid, deducted from CL balance | [ ] |
| 8.4 | 3rd emergency leave in the same month | Not allowed; extra absence = LOP | [ ] |
| 8.5 | Year end with unused CL | All carried forward, no cap; no encashment option anywhere | [ ] |
| 8.6 | Present days 21–26 (out of 26) | +2 additional CL | [ ] |
| 8.7 | Present days 15–20 | +1 additional CL | [ ] |
| 8.8 | Present days below 15 | +0 additional CL | [ ] |
| 8.9 | Boundary values: 14, 15, 20, 21, 26 present days | 0, 1, 1, 2, 2 | [ ] |
| 8.10 | Leave beyond CL + additional CL + comp off balance | Excess treated as LOP | [ ] |
| 8.11 | Admin grants comp off to one employee | Only that employee's balance increases | [ ] |
| 8.12 | Leave applied | PM approves → HR approves → final; HR cannot be skipped | [ ] |
| 8.13 | PM rejects | Request ends; HR does not see it as pending | [ ] |
| 8.14 | Branch Admin | Can manage leave for own branch only | [ ] |

- [ ] Leave types available: CL, Emergency Leave, Comp off, LOP (and nothing extra unintended).
- [ ] These rules are **configurable by Head Office HR** in settings, not hard-coded.

## 9. Holiday & team calendar (3.7, 3.8)

- [ ] State-wise holiday lists exist for every state where there is a branch.
- [ ] Only Head Office HR can create/edit holidays; Branch Admin view-only.
- [ ] Team calendar visible to managers and HR; **hidden from employees** (web and mobile).

## 10. Payroll (3.9, 4.5, 4.6)

### 10.1 Settings (editable, not hard-coded)

- [ ] EPF wage ceiling = **₹25,000** / month (effective 17 Sep 2026).
- [ ] PF rate 12% employee + 12% employer; max ₹3,000 each.
- [ ] ESI: gross ≤ **₹21,000** → employee 0.75%, employer 3.25%.
- [ ] PT slabs stored **state-wise**; Telangana: ≤ ₹15,000 nil · ₹15,001–20,000 ₹150 · > ₹20,000 ₹200.
- [ ] Income tax (new regime): no TDS up to ₹12.75 lakh/year.
- [ ] HR can change each limit in settings and the next payroll run uses the new value.

### 10.2 Structure & access

- [ ] Every designation has a salary structure template.
- [ ] Per-employee PF option: capped at ceiling **or** on actual wage.
- [ ] Per-structure ESI option: employer ESI out of CTC **or** on top of CTC.
- [ ] Payroll accessible only to Head Office HR, Admin, SuperAdmin.
- [ ] Payroll uses the 21st–20th attendance cycle.

### 10.3 Calculation checks (Telangana, monthly, ₹)

| Step | CTC 30,000 | CTC 60,000 | ✓ |
|------|-----------|-----------|---|
| Employer PF (12% of CTC, capped) | 3,000 | 3,000 | [ ] |
| Gross | 27,000 | 57,000 | [ ] |
| Basic (60% of Gross) | 16,200 | 34,200 | [ ] |
| Employee PF (12% of Basic, capped) | 1,944 | 3,000 | [ ] |
| ESI | Not applicable | Not applicable | [ ] |
| Professional Tax | 200 | 200 | [ ] |
| TDS | Nil | Nil | [ ] |
| **Net before other components** | **24,856** | **53,800** | [ ] |

Additional cases to run:

- [ ] Low-wage employee (gross ≤ ₹21,000): ESI 0.75% deducted from gross; employer ESI handled per the structure's option.
- [ ] PF on actual wage employee: PF exceeds ₹3,000 when wage > ₹25,000.
- [ ] Employee above ₹12.75 lakh/year: TDS is deducted.
- [ ] Employee in a non-Telangana branch: that state's PT slab applies.

### 10.4 LOP (4.5)

| Monthly CTC | Working days | Per-day LOP | Half-day LOP | ✓ |
|-------------|--------------|-------------|--------------|---|
| ₹25,000 | 26 | ₹961.54 | ₹480.77 | [ ] |
| ₹25,000 | 25 | ₹1,000.00 | ₹500.00 | [ ] |

- [ ] LOP is calculated on **CTC**, never on Basic.
- [ ] Half-day LOP works.
- [ ] Rounding on payslip matches the agreed rule (paise vs rupee).

### 10.5 Deductions from other modules

- [ ] Approved loan EMI is deducted automatically in the right month.
- [ ] Promotion with an effective date changes salary from that date (check mid-cycle effective dates).
- [ ] Approved expenses are **not** added to salary.

## 11. Payslip (3.10)

- [ ] Employee cannot view or download a payslip directly (web, mobile, direct URL/API).
- [ ] Employee sees a payslip **template** (earning and deduction heads only, no amounts that act as a payslip).
- [ ] Employee raises payslip request → HR approves → payslip shared with employee.

## 12. Approvals & workflows (3.11 – 3.14)

| Workflow | Expected flow | ✓ |
|----------|---------------|---|
| Leave | Project Manager → HR | [ ] |
| Documents | Branch Admin → Admin → SuperAdmin | [ ] |
| Promotion | HO HR raises → Admin / SuperAdmin approves (one level) → payroll updated | [ ] |
| Attendance regularization | Head Office HR | [ ] |
| Expenses | Employee submits with bills → HO HR approves → paid outside salary | [ ] |
| Comp off | Admin grants to an individual | [ ] |
| Loan / advance | Employee requests → Admin approves and sets EMI → EMI auto-deducted; outstanding balance shown | [ ] |

- [ ] Approvers are notified (in-app / push) when something is waiting.
- [ ] Requesters are notified on approval / rejection.
- [ ] Every step is in the audit trail.

## 13. Mobile app (3.15)

Check on **both Android and iOS**:

| Feature | Android | iOS |
|---------|---------|-----|
| OTP login with phone number | [ ] | [ ] |
| Geofenced punch-in and punch-out | [ ] | [ ] |
| Apply leave | [ ] | [ ] |
| Apply attendance regularization | [ ] | [ ] |
| Apply loan / advance | [ ] | [ ] |
| Submit expense with bill photo | [ ] | [ ] |
| View attendance and leave balance | [ ] | [ ] |
| View payslip template; raise payslip request | [ ] | [ ] |
| Manager approves requests from app | [ ] | [ ] |
| Location permission denied → clear message, no punch | [ ] | [ ] |
| Poor / no network → punch handled sensibly | [ ] | [ ] |

## 14. Reports (Section 5)

Each report opens with correct data and exports to **Excel and PDF**:

| Report | Correct data | Excel | PDF |
|--------|--------------|-------|-----|
| Attendance | [ ] | [ ] | [ ] |
| Leave | [ ] | [ ] | [ ] |
| LOP | [ ] | [ ] | [ ] |
| PF / ESI | [ ] | [ ] | [ ] |
| Payroll register | [ ] | [ ] | [ ] |
| Loan balance | [ ] | [ ] | [ ] |

- [ ] Report data respects role scoping (Regional Admin sees only own region, etc.).

## 15. Non-functional (Section 5)

- [ ] **Scale**: ~1,500 employees loaded; key pages (employee list, attendance, payroll run) respond acceptably.
- [ ] Payroll run for the full workforce completes in an acceptable time.
- [ ] **Security**: salary and bank data encrypted at rest; not exposed in API responses to unauthorized roles.
- [ ] OTP has expiry, retry limits and rate limiting.
- [ ] Sessions expire; logout works on web and mobile.
- [ ] No secrets, debug endpoints or test accounts with weak passwords left in production.
- [ ] **Audit trail** covers approvals, payroll changes and master-data edits, and cannot be edited by users.
- [ ] **Device integration**: all biometric devices online and syncing; offline devices raise an alert.

## 16. Sign-off

| Area | Tested by | Date | Result | Defects |
|------|-----------|------|--------|---------|
| Roles & access | | | | |
| Org / projects / onboarding | | | | |
| Attendance & shifts | | | | |
| Leave & calendars | | | | |
| Payroll & payslip | | | | |
| Workflows | | | | |
| Mobile (Android / iOS) | | | | |
| Reports | | | | |
| Non-functional | | | | |

---

### Points to confirm with the client (gaps / ambiguities in the requirements)

- [ ] **Who configures rules**: Section 2 says SuperAdmin configures access; Section 4 says Head Office HR configures business rules. Confirm both are implemented as intended.
- [ ] **LOP divisor**: per-day LOP uses *actual working days in the month*, while additional CL uses *present days out of 26*. Confirm which days count as "working days" (Sundays, holidays).
- [ ] **Employee PF cap on Basic**: formula caps Basic at ₹25,000 – confirm against "PF on actual wage" employees.
- [ ] **Leave year**: calendar year or financial year for the 12 CL and carry-forward?
- [ ] **Probation completion mid-year**: are 12 CL credited in full or pro-rata?
- [ ] **Sunday work**: does it also earn comp off, or only count as a full present day?

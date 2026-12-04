# Performance Review Build: Progress Note (updated 4 Dec 2026)

Companion to [PERFORMANCE_REVIEW_PLAN.md](PERFORMANCE_REVIEW_PLAN.md). Nothing below is committed yet.

## Status by phase

| # | Phase | Status |
|---|---|---|
| 1 | Case engine, Admin-directed steps, My tasks, notifications | Built, tested, browser-checked |
| 2 | Work evidence, suggested people, "Preview as" | Built, tested, browser-checked |
| 3 | Probation automation (pipeline, alert 7 days before, confirm / extend / not confirm) | Built, tested, browser-checked. Letters move to Phase 8 |
| 4 | Individual pay cases (pay change, salary/market correction, promotion, arrears) | Built, tested, browser-checked |
| 5 | Settings | Built: timings and questionnaires. Saved routes not built |
| 6 | Cycles and scope builder | Built: rules, preview, launch. Batch "What next" not built |
| 7 | Decision board | Built. No bulk pay grid; pay changes go one review at a time through the Phase 4 route |
| 8 | Share results, acknowledge | Built. The result PDF serves as the letter |
| 9 | PDFs | Built: Admin copy and employee copy. No cycle reports beyond the board |
| 10 | Reminders, pause / stop | Built: input reminders, overdue-probation reminder to Admin, pause / resume / stop / close. Translations not done |

## How Phase 4 works

1. Admin opens a review of kind **Review**, **Salary correction** or **Promotion**, then decides.
2. The decision raises the existing **Personnel Action**, with Admin as the maker. That action's own route supplies the
   second-person approval:
   - pay change: HR, then Payroll;
   - promotion: another Admin or the SuperAdmin.
3. When the action is applied, the signal in `apps/performance/services_case_pay.py` works out the arrears with
   `apps/payroll/services_revision_arrears.py`:
   - it covers only months already released;
   - it reuses the engine's `_compute_employee_payslip`, with the same loss of pay and proration;
   - it books one `PayrollAdjustment` into the next unpaid payroll month: ARREAR when the difference is positive, DEDUCTION
     (a recovery) when negative.
4. The review page shows the approval status and the arrears table.

New pieces:
- **Backend:**
  - `services_case_pay.py`, `views/case_pay.py`
  - URLs `cases/<id>/pay-options/` and `cases/<id>/arrears-preview/`
  - migrations `performance 0012` (outcomes) and `0013` (gives the Admin template `employees.raise_action`), both applied
    to the Neon dev database
  - tests in `tests_case_pay.py`
- **Frontend:** `PayOutcomePicker`, `ArrearsTable` and `PayOutcomeSummary`, plus a "What kind?" choice in Start a review.

## Phases 5-10: what was added (4 Dec 2026)

- **Backend (`apps/performance`):**
  - models: `models_cycles.py` (`ReviewSettings`, `CaseCycle`, `CycleScopeRule`); `ReviewCase.cycle`;
    `CaseDecision.shared_at` / `acknowledged_at`; `InputRequest.reminded_at`
  - migration `0014`, applied to the Neon dev database
  - services: `services_case_cycles.py`, `services_case_results.py`, `services_case_reminders.py`, `services_case_pdf.py`
  - views: `views/case_settings.py`, `views/case_cycles.py`, `views/case_results.py`
  - tests: `tests_case_cycles.py`
  - the daily task and `run_review_automation` also send reminders
- **Frontend:**
  - pages:
    - `/dashboard/reviews/cycles` and `/dashboard/reviews/cycles/[id]`
    - `/dashboard/reviews/settings`
    - `/dashboard/reviews/mine`
  - the employee's result on the review page
  - "Share with employee" and the PDF buttons under a decision
  - tests: `components/reviews/cycles.test.tsx`
- **Tests on 4 Dec:**
  - backend: 134 tests, all passing except 3 `PersonnelActionPositionTests`
  - `tests_case_cycles` (8) and `tests_cases` passed on a rerun after a fix: `share_result` now re-reads the case under a lock
  - frontend: type-check, lint and the review, route-guard and i18n tests all pass
- **Browser check on 4 Dec:**
  - settings page
  - cycle create → rule → preview → launch → board → stop
  - pay decision on SAL-2026-0001; its test pay-change request was then cancelled, so nothing is pending
  - sharing REV-2026-0001
- **Dev data:**
  - every active person in the dev database is "on probation", so a cycle only picks people when "Leave out people still
    on probation" is unticked
  - test cycle "Browser check cycle 2" is stopped

## Owner decisions on 4 Dec 2026

- Pending reviews are **not** shown on the home dashboards. The banner was removed; they appear only on the Reviews page.
- The probation data in dev is old: leave it as it is.

## Still open

1. **3 failing tests in `tests_assignment_guards_actions.PersonnelActionPositionTests`.** They fail without these changes
   too: the promotion route in the last commit is "another Admin", which the tests do not expect. Owner to decide whether
   the tests or the route is right.
   The 3 Dec run also had 3 failures in `tests_assignment_guards.EmployeeEditSensitiveSeatTests` and 1 in
   `tests_org_assignment_move`, which also predate this work. The call-site check failure was caused by this work and is fixed (the
   demo seeding helper is now on its exempt list).
2. Not built: saved routes, batch "What next", a bulk pay grid, cycle reports, translations of the new screens.
3. The reviews listed below.

## Decisions

- 288 people are still marked "on probation" although their probation ended long ago. **Owner's decision (3 Dec 2026): do
  not mark them confirmed.** They stay as they are and show as overdue in the probation list for Admin to decide one by one.

## Reviews required before merge (CLAUDE.md §13)

- **Security architect, then auditor:**
  - cycles: Admin opens reviews for many people at once; the employee sees their shared result and PDF (decision only)
  - the `_notify_next_approvers` change (approver alerts now go to fewer, prefiltered people)
  - the new `performance.admin` permission
  - `employees.raise_action` granted to the Admin template
  - `User.probation_end_override`
  - the `proxy.ts` token change
- **Chartered accountant (payroll logic):**
  - the arrears method
  - arrears are paid without PF, ESI, PT or TDS being recomputed on them (a limit of the existing engine)
  - a revision starting mid-month is paid by calendar-day share
- **SMTP:** it is not configured on dev, so emails are recorded as failed.
- **Translations:** the new screens are in English only.

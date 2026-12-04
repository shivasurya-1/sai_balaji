# Performance, Probation and Pay Revision: End-to-End Plan

One workspace, driven by the system, **owned by Admin**. Admin starts every review (or the system starts one and alerts Admin).
Admin directs every step of input (who is asked, what they may see, how long they have), sees the person's actual work, and makes the final decision. The system then applies the
outcome to the employee record and payroll. Everything happens on one page.

Status: **plan for approval** (revision 4). Date: 3 Dec 2026.

---

## 1. Principles

1. **Admin owns the process.** Only Admin / SuperAdmin can start, pause, extend or stop a cycle or a review. Only Admin makes
   the final decision. Managers, project in-charges and HR have **no authority** to start or stop anything; they give input
   only when Admin asks them to.
2. **One review, one place.** Every review is a *Review Case* with a step tracker. Everyone asked to act does it on that page,
   in their own step. Outcomes (confirmation, extension, increment, promotion, PIP, exit) are **applied from the case**.
3. **Decisions on evidence.** Each case shows what the person actually did in the period: project sites, project
   assignments, attendance, leave, goals and past reviews. Whoever is asked for input sees it, and so does Admin.
4. **Admin directs every step of input.** A review is a chain of input steps; the employee's own input is just one possible step.
   After each step, Admin chooses:
   - who to ask next (or to decide now);
   - **what that person may see** of the earlier inputs (nothing, or exactly the answers Admin picks);
   - how long they have.

   Every input is visible **only to Admin**, unless Admin shares a specific input with a specific next person. The employee
   might not be asked at all (for example, only the branch manager's view is collected). Section 6.
8. **Simple for Admin.** Guided, one question at a time, with sensible defaults and ready-made routes. Admin is never shown
   a wall of options (section 6.4).
5. **The system moves the work.** Alerts, reminders, escalations and phase changes are automatic. Nothing depends on someone
   remembering to open another screen.
6. **Nothing left hanging.** Every case ends in an Admin decision applied with an effective date and a letter, or is closed with
   a reason. Reports read from the same data.
7. **Reuse what works.** Changes are applied through the existing tested paths: confirmation, `EmployeeSalaryConfig` pay
   rows, promotion, payroll arrears, the separation request, the branded PDF engine.

---

## 2. Who can do what

| Action | Admin / SuperAdmin | HR | Manager / Project in-charge | Employee | Payroll |
|---|---|---|---|---|---|
| Start, pause, extend, stop a cycle | **Yes (only)** | No | No | No | No |
| Start an individual case (off-cycle appraisal, salary correction, promotion, PIP) | **Yes (only)** | No | No | No | No |
| Receive the probation alert (7 days before) | **Yes** | No | No | No | No |
| Choose each input step: who, in what order, what they see, how long | **Yes (only)** | No | No | No | No |
| Give input (an opinion, or the employee's own self-input) | If asked | If asked | If asked | If asked | No |
| See earlier inputs | **Yes, all** | Only what Admin shares with them for their step | Only what Admin shares with them for their step | Only what Admin shares with them | No |
| See the work-evidence panel | Yes | If asked for input | If asked for input | If asked for input | No |
| **Final decision** (rating, confirm / extend / not confirm, increment, promotion, PIP) | **Yes (only)** | No | No | No | No |
| Apply a pay change in payroll | Decision made by Admin | No | No | No | Applies it (existing Payroll step; cannot change the amount) |
| See the result and letter | Yes | After Admin shares it, if permitted | Only if Admin shares it with them | After Admin shares it | Pay changes only |

---

## 3. What exists today (reused) and what is missing

| Exists, reused | |
|---|---|
| `performance` app (cycles, goals, reviews, publish, acknowledge) | Becomes the case's review data |
| `RatingScale` (5 points), `Competency`, `ReviewTemplate`, `CalibrationSession/Adjustment`, `PerformanceImprovementPlan` | Wired in |
| Probation end = joining + 200 days (Leave Rules); daily job crediting leave after probation | Probation trigger |
| `PersonnelActionRequest` confirmation / pay change / promotion; `EmployeeSalaryConfig` with reasons; *Arrear* adjustments | Apply outcomes |
| **Work data:** `ProjectSiteAssignment` (sites and dates), `ProjectAssignment` (Project Budgeting), attendance, leave, goals, `Timesheet` lines with hours per project (feature-flagged) | Work-evidence panel |
| Celery beat, `send_template_email`, in-app notifications, branded PDF engine | Automation, letters, reports |

| Missing, added | |
|---|---|
| Admin-only control of cycles and cases | New permission `performance.admin`, held only by the Admin / SuperAdmin templates |
| Scope builder (branch, department, team, person, any mix) | Cycle setup |
| One page per review | **Review Case** |
| Input steps directed by Admin, with per-step sharing | `InputRequest`, `InputShare` |
| Work-evidence panel | Read-only service over existing data |
| Per-person probation end date (for extensions) | `User.probation_end_date` |
| Automatic triggers, reminders | Automation rules |
| Reports, letters | Section 13 |

---

## 4. The Review Case page

Every case opens at `/dashboard/reviews/<case>`. What you see depends on who you are.

**Admin's view.** The tracker, the work evidence, every input so far, and one guided "what next?" card:
```
┌ Back ────────────────────────────────────────────────────────────────────────────────────────────────┐
│ [icon] Probation review — Ravi Teja Reddy · Site Engineer · Bengaluru Branch › Park Grove              │
│        Probation ends 18 Dec 2026 (in 7 days) · Case PRB-2026-0142 · opened automatically 11 Dec       │
│                                                                                                        │
│  ✓ Ravi's own input ── ● Kiran Gowda (manager) ── ○ Branch manager ── ○ Your decision ── ○ Applied    │
│    done 12 Dec          due 16 Dec · sees Ravi's input   not asked yet                                 │
├───────────────────────────────────────────────────────┬────────────────────────────────────────────────┤
│ WORK EVIDENCE (1 Jun – 18 Dec)                        │ INPUTS  (only you see these)                   │
│  Sites: Park Grove 1 Jun–30 Sep · MSR 1 Oct–today     │  Ravi (self) — 4/5 · "Completed LT panel…"     │
│  Project assignments: 3 · Attendance 96% · LOP 1 day  │  Kiran Gowda (manager) — waiting, 4 days left  │
│  Sundays worked 4 · Overtime 22 h · Goals 3 of 4      │                                                │
└───────────────────────────────────────────────────────┴────────────────────────────────────────────────┘
```
The "what next?" card appears below whenever a step finishes (section 6.2). Timeline at the bottom.

**A person asked for input** (the employee, a manager, a branch admin, anyone): the header, the work evidence, **only the
earlier inputs Admin chose to share with them**, their own form, and the due date. Nothing else: no other inputs, no
Admin notes, no pay. After they submit, their form locks.

**The employee, when not asked for input:** nothing while the case is open. After Admin shares the result: the decision,
the effective date, the letter and an acknowledgement. Never other people's inputs, unless Admin shared one with them.

**My tasks** (dashboard card + bell + email) shows each person the steps waiting for them, with the due date counting down.
Admin's card shows "needs your next step" items as soon as any input arrives.

---

## 5. Work-evidence panel: what the system shows

Gathered automatically for the case's period; read-only; nobody has to look anything up.

| Item | Source |
|---|---|
| Project sites worked at, with dates and the in-charge | `ProjectSiteAssignment` |
| Project assignments (role, project status, dates) | `ProjectAssignment` (Project Budgeting sync) |
| Hours per project | `Timesheet` lines, when timesheets are switched on |
| Attendance %, late marks, half days, LOP days, Sundays worked, overtime | Attendance records |
| Leave taken by type; comp off | Leave requests |
| Goals and their status; goal ratings | `Goal` |
| Previous reviews and outcomes; previous pay changes | Cases and `EmployeeSalaryConfig` history |
| Current CTC | **Admin only** |
| Documents pending; warnings / PIPs | Document approvals, PIP cases |

---

## 6. Inputs: Admin directs every step

### 6.1 The input chain
A review collects inputs one step at a time (or several in parallel), then Admin decides. Each step is one person (or a role,
such as "reporting manager") answering a short form. **The employee's own input is optional, like any other step.**

Examples, all valid:
- *Ravi* → *his manager* (sees Ravi's input) → *the branch admin* (sees nothing) → Admin decides.
- *The branch manager only* → Admin decides (Ravi is never asked).
- *Manager* and *site in-charge* at the same time, neither sees the other → Admin decides.
- *Nobody* → Admin decides straight away from the work evidence.

### 6.2 After every step: the "what next?" card
When an input arrives (or Admin opens a new case), Admin sees **one** card with one question and pre-filled defaults:

```
┌ What next for Ravi's review? ─────────────────────────────────────────────────────────┐
│  Kiran Gowda (manager) has sent his input.                                             │
│                                                                                        │
│  ( ) Ask someone else            ( ) I'll decide now                                   │
│                                                                                        │
│  Ask:    [ Branch admin — Rahul Pawar ▾ ]          (+ add another person)              │
│  Show them:  [ ] Ravi's own input   [ ] Kiran's input        (nothing is shown unless   │
│                                                              you tick it)              │
│  Time to answer:  ( 3 days ) ( 5 days ) ( 1 week ) ( pick a date )                     │
│                                                                                        │
│  Rahul will see this in his tasks and by email, due 20 Dec.     [ Preview as Rahul ]   │
│                                                              [ Cancel ]  [ Send ▸ ]    │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

- **Who:** a short list of the likely people for this employee (manager, site in-charge, branch admin, manager's manager),
  already named; "someone else" opens a search.
- **Show them:** a tick per earlier input, all **unticked by default**. Optional "hide who wrote it" per input.
- **Time to answer:** chips with a sensible default; reminders are set automatically from it.
- **"Preview as Rahul"** shows exactly the screen that person will get, before sending.
- **One sentence** always says what will happen next ("Rahul will see this in his tasks…").

### 6.3 Plan ahead, or go step by step
- **Step by step** (the default for single cases): the "what next?" card appears after every input.
- **Plan the route now** (useful for cycles): Admin picks a ready-made route, or builds one by adding steps; each step has who,
  what they see, and how long. Ready-made routes:
  - *Employee, then manager (manager sees employee's input)*
  - *Manager only*
  - *Branch admin only*
  - *Manager and site in-charge together (neither sees the other)*
  - *Employee, then manager, then branch admin*
  - *No inputs: I'll decide*
  - *Custom…*
- **Mixed:** a planned route can include "**stop and ask me**" points, where the case waits for Admin's "what next?" before continuing.
- **In a cycle,** a step finishing for many people shows one batch card: *"14 of 20 employee inputs are in. Send these 14 to
  their managers, showing the employee's input, due in 5 days? [Send] [Change…]"*. Admin can still open any single case and
  change its route.
- **Saved routes:** any custom route can be saved by name and reused (for example "Site engineer probation").

### 6.4 Keeping it simple for Admin (design rules for every Admin screen)
1. **One decision per screen.** Wizards ask one thing at a time, with Back and Next; never a long form.
2. **Defaults always filled in.** Admin can accept and move on; changes are optional.
3. **Plain words.** "Who should we ask next?", not "Configure reviewer routing".
4. **At most four choices visible.** Anything else sits under "More options".
5. **Always say what happens next**, in one sentence, before every Send / Launch / Decide.
6. **Preview before sending.** "Preview as …" for every request and for the employee's result.
7. **Undo for 10 minutes** after sending a request or sharing a result, if nobody has opened it yet.
8. **Status in words and colour:** Waiting · Due in 2 days · Overdue · Done. Never codes.
9. **Empty and first-time screens teach.** A short "how this works" with a "Start your first review" button.

### 6.5 Alerts on dashboards
- Each request creates a **My tasks** item on that person's dashboard, a bell notification and an email, with the due date.
- **Reminders:** automatic from the time Admin chose (half-way, the day before, on the day). Overdue requests are flagged to
  Admin, who can wait, ask someone else, or decide without it.
- Admin's dashboard shows: inputs just arrived (needs your next step), overdue requests, probation alerts, and cases ready for a decision.

### 6.6 Who sees what (enforced in the API, tested)
- **Admin** (`performance.admin`) sees every input.
- **A person asked for input** sees their own draft and exactly the inputs Admin shared **for that step**, labelled with the
  writer's name unless Admin hid it. Nothing more, even if they hold another role.
- **The employee** sees only what Admin shares: inputs shared for their step, and the final result.
- **Sharing is logged:** who shared which input with whom, and every view. Inputs never appear in employee-facing PDFs unless
  Admin shared them with the employee.

---

## 7. Case types

### 7.1 Probation confirmation (automatic, Admin decides)

| # | Step | Who | What happens |
|---|---|---|---|
| 0 | **Alert** | System → **Admin** | 7 days before the probation end date: "Ravi's probation ends 18 Dec". The case opens automatically and Admin gets the "what next?" card, pre-filled with the default route from Settings (for example, *employee, then manager*). Admin can accept, change it, or decide straight away. |
| 1 | Inputs (optional) | Whoever Admin asks, step by step | Each sees the work evidence and only the earlier inputs Admin shares; due before the end date |
| 2 | **Admin decision** | Admin | *Confirm* (from the end date), *Extend probation* (30 / 60 / 90 days or a date; can repeat with no limit), or *Do not confirm*, with rating and reason |
| 3 | **Applied automatically** | System | *Confirm*: the employee becomes Confirmed; held-back leave is credited; confirmation letter. *Extend*: `probation_end_date` moves; a new alert is scheduled 7 days before the new date; extension letter; the extension count shows. *Do not confirm*: a separation request opens, linked to the case. |
| 4 | Letter shared | Admin (one click) | The employee sees the letter in ESS and acknowledges |

If Admin hasn't decided by the end date, the case is flagged red. Admin is reminded every 2 days. The employee stays on probation
(**never auto-confirmed**).

### 7.2 Company review cycle (Admin starts)

One **cycle workspace** holds the whole cycle; each participant has their own case inside it.

| # | Step | Who | Notes |
|---|---|---|---|
| A | **Set up** (wizard) | Admin | Section 8 |
| B | **Launch** | Admin | Headcount preview by branch / department / team; launch creates the cases and sends the first step of the chosen route |
| 1-2 | Inputs (optional) | Whoever the route (or Admin, step by step) asks: the employee, manager, site in-charge, branch admin… | Batch "what next?" cards as steps finish (section 6.3); each person sees only what Admin shares |
| 3 | **Admin decisions** | Admin | Per person, or on the **decision board**: everyone in the cycle, filterable by branch / department / team, with rating, inputs summary, evidence highlights and the recommended increment from the matrix. Distribution against the guideline is shown, not enforced. |
| 4 | **Compensation** (if on) | Admin | Increment / promotion / bonus per person within the budget per branch; totals live |
| 5 | **Applied automatically** | System | Pay changes and promotions from the cycle's effective date (arrears if late); PIP cases for those chosen; letters |
| 6 | **Share results** | Admin | All at once or per group; employees see the result and letter, and acknowledge |
| C | **Close** | Admin | Blocked until every case is decided or closed with a reason |

Admin can **pause** a cycle (reminders stop, nothing can be submitted), **extend** any due date, or **stop** a cycle
(open cases close as "Cycle stopped"; nothing is applied). Each of these needs a reason, logged on the timeline.

### 7.3 Individual case (Admin starts, any time)

From the employee's profile or Reviews: **"Start a review or pay change"** (Admin only).

| Type | Steps |
|---|---|
| Off-cycle appraisal | Inputs (optional, step by step) → Admin decision (rating, increment / promotion / none) → applied → letter |
| **Salary correction** | Admin enters the corrected CTC, effective date and reason → Payroll applies it (cannot change it); **arrears or recovery calculated automatically** → employee notified |
| Market correction / special increment | Admin decides → applied → letter |
| Promotion | Admin picks the new designation and CTC (inputs optional) → applied (designation + pay) → letter |
| PIP | Admin sets goals, check-in owner and end date → check-ins (by whom Admin chose) → Admin's final decision: successful / extend / exit |

---

## 8. Cycle setup: Admin's wizard (fully customisable)

**1. Basics**
- Type: annual, half-yearly, quarterly, project close-out, ad hoc.
- Name and period.
- Template and the 5-point scale.

**2. Who is in it.** A scope builder: add any number of rules, each **include** or **exclude**, in any mix:

| Rule | Examples |
|---|---|
| Whole company | — |
| Region | Telangana |
| **Branch** | Bengaluru Branch, Mumbai Branch |
| **Department** (org unit, with or without its sub-units) | Bengaluru Branch › Site Execution |
| **Team** (everyone reporting to a person, directly or all levels) | Prakash Nayak's team |
| Project site | Park Grove, MSR |
| Position / designation, grade | Electrical Engineer |
| Employment type | Permanent only |
| **Single person** | Ravi Teja Reddy |

Example: *"Bengaluru Branch + Pune Branch, excluding Site Execution, plus Sravya Sastry"*. A live preview updates as rules
are added: the count by branch / department / team, with every name listed.

**3. Eligibility.** Each rule can be switched off:
- joined before a date;
- exclude people on probation (they have their own probation cases);
- exclude people on notice;
- minimum days worked.

The list shows who each rule excluded, and Admin can add any of them back.

**4. Inputs.** Section 6.3: a ready-made route, a custom route (with "stop and ask me" points), or step by step. Each step sets
who, what they see and how long. This sets the default for every case in
the cycle, and Admin can change any single case later.

**5. Questions.** The form each step answers (from the template, or a short custom list).

**6. Compensation.** On or off:
- effective date;
- arrears if late;
- budget % per branch;
- rating → increment guideline (example: 5 → 12-15%, 4 → 8-11%, 3 → 5-7%, 2 → 0-3%, 1 → 0% + PIP suggested).

**7. Reminders.** Timing for people asked for input, plus Admin's own reminders.

**Summary → Save draft or Launch.**

---

## 9. Automation rules (Settings › Reviews › Automation; Admin only)

| Trigger | Default timing | Action | Notified |
|---|---|---|---|
| Probation end date approaching | 7 days before | Open a probation case; Admin gets the "what next?" card with the default route | **Admin** |
| Probation not decided | On the end date, then every 2 days | Flag red | Admin |
| Extended probation approaching end | 7 days before the new date | Open a new probation case | Admin |
| Input request due | Half-way, the day before, on the day | Reminder | That person |
| Input overdue | Every 2 days | Reminder; Admin sees "overdue" and can decide without it | Person, Admin |
| Cycle dates | On the date | Close input steps / open decisions | Participants, Admin |
| Admin decision applied | Instantly | Pay change / promotion / confirmation / extension / separation / PIP, and the letter drafted | Payroll (pay), Admin |
| Person asked for input left or changed role | Instantly | Request cancelled; Admin alerted to pick someone else | Admin |
| Employee separated | Instantly | Open cases close as "Left during review"; a not-yet-effective increment is cancelled | Admin |
| Annual cycle due (optional) | E.g. 1 March | Draft cycle prepared from last year's settings for Admin to launch | Admin |

A daily job (Celery beat) plus instant triggers on each action. A "Run now" button and a management command exist for test
servers without a scheduler (this local preview has no Redis).

---

## 10. Data model

New or changed (each with `created_at`, `updated_at`, `db_table`, `__str__`, UUID keys, and a migration):

| Table | Purpose |
|---|---|
| `ReviewCase` | One per person per review: type, number, employee, cycle (null if individual), period, status, current step, decision, opened by (Admin or rule) |
| `CaseStep` | Steps with assignee, due date, done at, form data |
| `InputRequest` | One step: case, order (or parallel group), who (person, or role resolved at send time), why chosen, questions, due date, answers, rating, submitted at; **readable only by Admin and the person asked** |
| `InputShare` | Which earlier input Admin shared with which step, and whether the author's name is hidden; drives what each person sees |
| `InputView` | Log of each time an input was viewed (who, when) |
| `ReviewRoute` | Saved routes (ready-made and Admin's own): ordered steps with who / show / duration / "stop and ask me" |
| `CaseDecision` | Admin's outcome: rating, confirm / extend (+ new end date) / not confirm, increment %, new CTC, designation, bonus, PIP, effective date, note; links to the applied change and the letter |
| `CaseEvent` | Timeline and audit trail (+ `AuditLog`) |
| `AutomationRule` | Trigger, offset, enabled, default route |
| `User.probation_end_date` | Per person; set at joining; moved by extensions; used by leave, attendance and payroll |
| `ReviewCycle` + fields | Type, template, scale, route, compensation, reminders, status (draft / live / paused / stopped / closed) |
| `CycleScopeRule`, `CycleParticipant` | Scope rules (company / region / branch / department / team / site / position / grade / employment type / person; include or exclude) and the snapshot frozen at launch |
| Existing, now used | `PerformanceReview`, `Goal`, `RatingScale`, `Competency`, `ReviewTemplate`, `PerformanceImprovementPlan` |

---

## 11. Following the data: no loose ends

| Situation | What the system does |
|---|---|
| Confirmed | Confirmed from the probation end date; held-back leave credited; letter on file |
| Probation extended (any number of times) | `probation_end_date` moves; leave stays held back; next alert scheduled; letter; count and total days shown |
| Not confirmed | Separation request opened and linked; the case stays open until the separation is processed |
| Increment for a past month | Pay row from the effective date; month-wise arrears in the next payroll run; the payslip shows "Increment arrears" |
| Payroll month locked | Arrears go to the next open payroll; closed cycles are never edited |
| Salary correction lowers pay | Recovery shown to Admin before deciding; the employee is notified before the payroll run |
| Person asked for input doesn't answer | Reminders; Admin sees "overdue" and may decide anyway |
| Person asked for input leaves | Request cancelled; Admin alerted |
| Employee transfers mid-cycle | Case continues; the branch at decision time is recorded |
| Employee resigns | Open cases closed; a pending increment is cancelled with a reason |
| Duplicate trigger | Never two open cases of the same type for one person |
| Letters | Company-branded PDF; shared with the employee only when Admin shares it; stored in employee documents |

---

## 12. Screens

| Screen | Who |
|---|---|
| **My tasks** (dashboard card + bell) | Everyone: what is waiting for me |
| **Review Case page** (section 4) | Admin (full), people asked for input (their step + what Admin shared), employee (result) |
| **Reviews home** (Admin): *Alerts* (probation endings, overdue), *Active cases*, *Probation pipeline* (ending in 30/60/90 days), *Cycles*, *Individual changes*, *Reports* | Admin |
| **Cycle workspace** (Admin): wizard → preview → launch → tracker → decision board → compensation → share results → close | Admin |
| **My tasks › Input requests** | Anyone asked, including the employee |
| **ESS › My reviews** | Employee: their input steps (if asked), results, letters, acknowledge |
| **Employee profile › Reviews & pay history** + "Start a review or pay change" (Admin only) | Admin |
| **Settings › Reviews** (Admin only): scale, templates, questions, saved routes, automation, letters | Admin |

The Performance item in the top menu is shown with full features only to Admin; others see My tasks and their own reviews.

---

## 13. Reports and PDFs

| Report | Format | Who |
|---|---|---|
| Individual review report: decision, rating, evidence summary | PDF | Admin; the employee's copy **excludes inputs** unless Admin shared them with the employee |
| Admin case report: every input, who gave it, and what was shared with whom | PDF | Admin only |
| Confirmation / extension / increment / promotion / correction letters | PDF; bulk ZIP | Admin; employee after sharing |
| Probation pipeline | Screen + Excel + PDF | Admin |
| Cycle summary (by branch / department / team, rating spread) | PDF + Excel | Admin |
| Increment register (cycle + off-cycle, arrears) | Excel + PDF | Admin, Payroll |
| Audit (decisions, applied changes, input shares and views) | PDF | Admin, auditor |

---

## 14. Controls

- **`performance.admin`** (new), held by the Admin / SuperAdmin templates only, is required to:
  - start, pause, extend or stop a cycle;
  - start a case;
  - direct input steps (who, what they see, how long);
  - read all inputs;
  - decide;
  - share results.

  The existing `performance.manage_cycles` and `performance.review_team` lose those powers.
- **People asked for input** need no permission: access is per request, to that one case and only what Admin shared, until they submit.
- **Payroll** keeps its existing step to apply pay rows; it cannot change Admin's amounts.
- **Separation of duties:** an Admin cannot decide their own case; a SuperAdmin decides it.
- **Audit:** every action, decision, applied change, input share and view is recorded.
- **House rules:** this touches payroll, access scope and personal data, so per CLAUDE.md §13 it goes through
  security-architect, then auditor review before merge. Payroll-accountant reviews arrears and corrections; a practising CA
  signs off payroll logic.

---

## 15. Build phases

| # | Phase | Delivers | Demo |
|---|---|---|---|
| 1 | **Case engine + My tasks + Admin control** | `ReviewCase`, steps, decisions, timeline; case page with the three views; `performance.admin`; My tasks | Admin opens a test case, asks 2 people, both answer from My tasks, Admin decides; the employee sees nothing until it is shared |
| 2 | **Work evidence + Admin-directed inputs** | Evidence service; `InputRequest`, `InputShare`, saved routes; the "what next?" card with preview; API tests proving each person sees only what Admin shared | Admin asks Ravi first, then his manager (showing Ravi's input), then the branch admin (showing nothing); each sees exactly that |
| 3 | **Probation automation** | `probation_end_date` + backfill; alert rule; confirm / extend (repeatable) / not confirm applied; letters | Admin is alerted 7 days before; extends 60 days; the new date and next alert show; then confirms; leave is credited |
| 4 | **Individual cases** | Off-cycle appraisal, salary correction (arrears/recovery), market correction, promotion, PIP | Admin corrects a CTC back to 1 Sept; the next payroll shows 3 months of arrears |
| 5 | **Settings** | Scale, templates, questions, saved routes, automation rules (Admin only) | Admin changes the probation alert to 10 days |
| 6 | **Cycle wizard + scope builder + launch** | Branch / department / team / person rules with include/exclude and live preview; launch | "Bengaluru + Pune, minus Site Execution, plus one person" previews and launches |
| 7 | **Decision board + compensation** | Board by branch / department / team; budget; apply | Admin decides 40 people on one screen; pay changes are created with the cycle's effective date |
| 8 | **Share results + acknowledge** | Employee result screen, letters | Employees acknowledge; letters are in their documents |
| 9 | **Reports & PDFs** | Section 13 | The employee PDF has no inputs (unless shared); the Admin PDF has them all |
| 10 | **Reminders, pause / stop, polish** | Section 9 complete | An overdue input request triggers a reminder; pausing a cycle stops reminders |

---

## 16. Decisions (3 Dec 2026)

| # | Question | Decision |
|---|---|---|
| 1 | Who starts, pauses or stops a cycle or a case | **Admin / SuperAdmin only**; managers and HR cannot |
| 2 | Who receives the probation alert | **Admin**, 7 days before the end date |
| 3 | Final decision maker | **Always Admin**, for every case type |
| 4 | Scope | Fully customisable: branch, department, team, single person (and region, site, position, grade, employment type), include or exclude, any mix |
| 5 | Inputs | **Admin directs every step**: whether to ask, whom, in what order (or together), and how long; the employee may or may not be asked; none is allowed |
| 6 | Input visibility | **Admin sees all.** Others see only the earlier inputs Admin shares for their step (optionally without the author's name) |
| 7 | Work evidence | Shown to Admin and to anyone asked for input: sites, project assignments, timesheet hours (if on), attendance, leave, goals, past reviews |
| 8 | Rating scale | 5 points |
| 9 | Distribution | Guideline only, shown on the decision board |
| 10 | Probation extensions | Repeatable, no limit; each with a reason and a letter |
| 11 | Unanswered probation | Never auto-confirm; flag red and remind Admin |
| 12 | Payroll | Applies Admin's pay decisions through its existing step; cannot change amounts |
| 13 | Admin screens | Guided and simple: one decision per screen, defaults filled in, at most four choices visible, preview before sending, undo for 10 minutes (section 6.4) |
| 14 | Alerts | Every request appears on the person's dashboard (My tasks + bell + email) with a countdown and automatic reminders |

---

## 17. Architecture and implementation

### 17.1 Rules for every phase (so nothing existing breaks)
- **Additive only.** New tables, new endpoints and new screens. The existing `performance` models, endpoints
  (`/api/performance/…`), the Performance hub, ESS appraisals and the payroll / personnel-action code are not changed. They are
  reused by calling their services, never by editing them.
- **Migrations:** new tables and nullable new fields only, plus `get_or_create` data migrations. Each migration is checked with
  `makemigrations --check` and `migrate --plan` before it runs.
- **Feature switch:** the new Reviews menu and dashboard card appear only for people with a role in reviews (Admin, or someone
  with an open request), so nobody else sees anything change.
- **Tests:** every phase adds backend tests (`apps/performance/tests_cases*.py`, run in CI on PostgreSQL) and frontend tests
  (vitest). The existing test suites must stay green.
- **House rules:** files ≤ 300 lines, functions ≤ 50, `core/responses` envelope, explicit serializer fields, pagination on
  lists, `endpoints.ts` paths, `useFetch` hooks, typed props, no `any`, the shared page header and Back.

### 17.2 Backend (inside `apps/performance`; same domain, so no new app)
| File | Holds |
|---|---|
| `models_cases.py` | `ReviewCase`, `InputRequest`, `InputShare`, `InputView`, `CaseEvent`, `CaseDecision`, `Questionnaire` |
| `services_cases.py` | Open, decide, close a case; numbering; events |
| `services_case_inputs.py` | Send a step (who, what they see, how long), save draft, submit; the **visibility rules** (one place) |
| `services_case_people.py` | Suggested people for a case: reporting manager, manager's manager, branch admin, site in-charge |
| `services_case_notify.py` | My-tasks notifications (in-app + email via `send_template_email`) |
| `serializers_cases.py` | Role-aware payloads: Admin sees everything; a person asked sees their step + what was shared |
| `views/cases.py`, `views/case_inputs.py`, `views/case_tasks.py` | Thin views: permission, validate, call service, envelope |
| `urls.py` (added lines) | `cases/`, `cases/<id>/`, `cases/<id>/requests/`, `cases/<id>/decide/`, `cases/<id>/close/`, `cases/<id>/people/`, `requests/<id>/` (draft), `requests/<id>/submit/`, `tasks/`, `questionnaires/` |
| `migrations/0008…` | Tables; `performance.admin` permission given to the Admin template; default questionnaires; email template |

`performance.admin` is a code-defined permission (`permissions_registry`), added to the **Admin** preset; the SuperAdmin is the
superuser and passes every check.

### 17.3 Frontend
| Path | Holds |
|---|---|
| `lib/api/endpoints.ts` | `API.reviews.*` |
| `types/reviewCase.ts` | Case, step, input, question, task types |
| `hooks/useReviewCases.ts`, `useReviewCase.ts`, `useReviewTasks.ts`, `reviewCaseActions.ts` | Data (`useFetch`) and actions |
| `app/dashboard/reviews/page.tsx` | Admin's Reviews home: "Start a review", cases list |
| `app/dashboard/reviews/[id]/page.tsx` | The Review Case page |
| `app/dashboard/reviews/tasks/page.tsx` | My tasks (everyone) |
| `components/reviews/*` | Step tracker, inputs panel, **What next card**, input form with the optional questionnaire, decision card, start-review wizard, my-tasks card |

### 17.4 Phases as built
| # | Phase | Status |
|---|---|---|
| 1 | Foundation: permission, case engine, Admin-directed steps with sharing and due dates, optional questionnaire, decision, My tasks, notifications; Reviews home, case page, start wizard, What next card | **built** (3 Dec 2026) |
| 2 | Work evidence panel, suggested people, "Preview as" | **built** (3 Dec 2026) |
| 3 | Probation automation (per-person end date, alert, confirm / extend / not confirm, letters) | **built** (3 Dec 2026), except letters, which move to Phase 8. The end date is `User.probation_end_override` (null = joining date + Leave Rules days); confirm reuses the Confirmation action; not confirm opens a Termination separation request; pipeline with search on Reviews home |
| 4 | Individual pay cases (salary correction with arrears, market correction, promotion) | **built** (4 Dec 2026), browser-checked: the decision raises a pending HR → Payroll pay change |
| 5 | Settings: questionnaires, saved routes, automation rules | **built** (4 Dec 2026): Reviews › Settings (probation alert days, reminder interval, questionnaires create / edit / retire). Saved routes **not built** (Admin still picks people per step) |
| 6 | Cycles: wizard, scope builder, launch, batch What next | **built** (4 Dec 2026): Reviews › Review cycles (company / branch / department / team / person, include or leave out, probation / notice / joined-before filters, live preview, launch). Batch What next **not built** (each review is directed on its own page) |
| 7 | Decision board + compensation | **built** (4 Dec 2026): decision board per cycle; a cycle review can end in a pay change or promotion through the Phase 4 route. No bulk pay grid |
| 8 | Share results, acknowledge, letters | **built** (4 Dec 2026): share (refused while a pay change is unapproved), My review results, acknowledge. Letters are the result PDF |
| 9 | Reports and PDFs | **PDFs built** (4 Dec 2026): Admin copy (with inputs and timeline) and employee copy (decision only). Cycle reports beyond the board **not built** |
| 10 | Reminders, escalations, translations of the new screens | **built in part** (4 Dec 2026): input reminders (due tomorrow / today, then every N days, not while paused), Admin reminder for overdue probation, pause / resume / stop / close. Translations **not done** (English only) |

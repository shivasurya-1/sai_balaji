# Sai Balaji HRMS: new requirements (December 2026)

Status: **gathering requirements, nothing built yet.** Open questions are in section 6.
Written 2026-12-16 from the client's requests as passed on by the project lead.

---

## 1. Two kinds of people: Employees and Workers

The company has two groups of staff:

| | Employees | Workers |
|---|---|---|
| ID format | `E` + joining month + joining year + 3-digit number | `W` + running number (`W1`, `W2` …) |
| Existing IDs | **Kept exactly as they are** | **Start fresh**: old IDs from the previous HRMS are not reused |
| Payroll | Normal payroll with payslips | Payroll runs in this app, but **no payslips** (an on/off setting) |
| App access | Web + mobile app | Web + mobile app, mostly **mobile number + WhatsApp OTP** |
| Attendance correction | Yes | Yes (an on/off setting) |
| Leave | Casual leave earned from attendance (section 3) | **No leave of any kind** |
| Absence | Paid from casual leave balance, otherwise loss of pay | Every absent day is **loss of pay** |
| Leave and attendance rules (probation, extra CL, emergency leave, etc.) | Apply | Do not apply |

## 2. Staff IDs

### 2.1 Employees
- Format: `E` + **MM** (joining month) + **YY** (joining year) + **NNN** (3-digit count of people who joined that month, starting at 001).
  - Example: the 1st employee to join in March 2026 → `E0326001`, the 2nd → `E0326002`.
- The count restarts at 001 each month.
- **Existing employees keep their current IDs.** They already follow this rule, so the new rule applies only to new onboarding.

### 2.2 Workers
- Format: `W` + running serial number: `W1`, `W2`, `W3` … No month, year or zero-padding.
- The number never resets.
- **Workers start fresh.** Their IDs from the previous HRMS are not carried over; existing workers are renumbered from `W1`.

## 3. Casual leave for employees (earned from attendance)

### 3.1 No upfront grant
- There is **no fixed 12 casual leaves a year** given upfront.
- Casual leave is **earned each salary month from attendance**, up to **12 a year**.

### 3.2 Attendance period for each salary month
The attendance for a salary month starts on the **20th of the previous month** and runs for **as many days as the salary month has**:

| Salary month | Days in month | Attendance counted |
|---|---|---|
| December | 31 | 20 Nov → 20 Dec |
| January | 31 | 20 Dec → 19 Jan |
| February | 28 | 20 Jan → 16 Feb |
| March | 31 | 20 Feb → 22 Mar |

(Day 1 is the 20th; the last day is day 28/30/31.) See question Q1 about gaps and overlaps.

### 3.3 Leave earned per period

| Days present in the period | Casual leave earned |
|---|---|
| Fewer than 15 | 0 |
| 15 – 20 | 1 |
| 20 – 26 | 2 |

Total earned in a leave year cannot exceed **12**.

### 3.4 Probation
- Probation is **200 days** from joining.
- No casual leave is earned during probation.
- After probation, casual leave is earned from each period's attendance like everyone else, starting from the next period (see Q5).

## 4. Payroll for workers
- Workers' pay is calculated through the normal payroll run (attendance, loss of pay, deductions).
- **No payslips** are generated or shown for workers.
- Add a **setting to switch worker payslips on or off** (default: off).
- Absent days are loss of pay; there is no leave balance to draw from.

### 4.1 Attendance correction for workers
- Workers have no leave, but the client wants them to be able to **request attendance correction** (missed punch, device error, etc.).
- Add a setting to **switch attendance correction for workers on or off** (default: on).
- **Today:** attendance correction already exists for everyone. A request is approved by the manager and/or HR, and the attendance for that day is then recalculated. Workers can use it today if they have an app login.
- **Change:** add the on/off setting. When it is off, workers cannot raise a request and none can be raised for them. Depending on Q17, let a site Project Manager or HR raise it on a worker's behalf.

### 4.2 Workers use the app; login by mobile number with WhatsApp OTP
- Workers **use the app** (web and mobile). Workers' payroll also **runs in this app**.
- Login supports **both**:
  - **Email** (as today), and
  - **Mobile number + one-time code (OTP) sent on WhatsApp.** Most workers will log in this way.
- **Today:**
  - Login is email + password only. OTP exists only for forgot-password, and only by email.
  - Every user must have a **unique email**; the phone number is optional and not unique.
  - A WhatsApp channel is planned in the notification code but **not built**: no WhatsApp provider is connected.
- **Change:**
  1. Connect a WhatsApp Business API provider and an approved OTP message template (needs the client's WhatsApp Business account, Q19).
  2. Add "log in with mobile number": enter number → receive a 6-digit OTP on WhatsApp → log in. Codes expire, are single-use, have limited attempts, and requests are rate-limited.
  3. Make the mobile number **unique** per person and allow people **without an email** (workers), so a worker can exist with a mobile number only.
  4. Keep email login as it is for anyone who has an email.
  5. Same flow on the mobile app.

> Change from earlier: on 2026-12-10 workers were treated as attendance-only and paid outside the app. They now go through payroll.

## 5. What the app does today, and what has to change

### 5.1 Staff IDs
**Today** (Settings → Employee ID, added 2026-12-14):
- Employees: `E` + MM + YY + 3-digit monthly number. **Matches the requirement.**
- Workers: `W` + MM + YY + 3-digit monthly number (e.g. `W1124001`). **Does not match.** This format was recorded as an owner decision on 15 Dec 2026 (CLAUDE.md §13), so the owner must confirm the switch to `W1`, `W2` … before it is built.
- Temporary staff: `E-` + running number (`E-001`).
- Imported IDs are kept, and new numbers continue after the highest one in use.

**Change:**
- Add a worker format of "letter + running number, no padding" (`W1`, `W2` …).
- A one-time renumbering of existing workers from `W1`, keeping the old code on record so search and history still find them.
- Biometric devices identify people by their ID. Renumbering workers means updating them on the devices (see Q9).

### 5.2 Casual leave
**Already built:**
- 200-day probation (Settings → Leave rules).
- Monthly casual leave earned from attendance, with editable slabs (currently 15–20 → 1, 21–26 → 2). Skips people on probation and never credits a period twice.

**Conflicts with the requirement:**
1. Casual leave is still set to **12 days upfront** each year, and new joiners get a part of it when probation ends. Attendance-based leave is added **on top**.
2. **No 12-a-year limit** on attendance-based leave.
3. The pay period is **fixed at the 21st to the 20th**. There is no "start on the 20th, run for the salary month's length" option. The dates are worked out separately in payroll, the pay calendar and the leave credit.
4. Exactly 20 days sits in both slabs; fractional days such as 20.5 currently earn nothing.
5. Credits are not written to the leave history, and employees cannot see how each leave was earned.
6. Workers are not excluded from casual leave.

**Change:**
1. Stop the 12-day upfront grant for casual leave: no start-of-year credit, no part-grant after probation.
2. Add a "maximum earned per year" setting (12) in Leave rules.
3. Set the slabs to the agreed boundaries.
4. Add a pay period option "starts on the 20th, length = days in the salary month". Use one shared calculation for payroll, the pay calendar and casual leave.
5. Record each credit in the leave history and show it to the employee (e.g. "20 Jan – 16 Feb: 22 days present → 2 CL").
6. Exclude workers from all leave: no balances, no leave requests, no credits.
7. Correct balances for anyone already given the 12-day lump (one-time fix, after Q7).
8. Automated tests for periods, slabs, the yearly limit, probation and worker exclusion.

### 5.3 Worker payroll
**Today:** payroll treats only *temporary* staff differently (no PF/ESI). There is no worker-specific payslip rule.

**Change:**
- Add a "Generate payslips for workers" on/off setting.
- When off: no payslip PDF, email, download or self-service view for workers. Payroll calculations, bank file and reports still include them.
- Workers' absences go straight to loss of pay.

---

## 6. Open questions (answers to be filled in)

**Casual leave**

- **Q1. Period dates.** With "20th + days in salary month", periods overlap or leave gaps: 20 Dec falls in both December and January, and 17–19 Feb falls in no period. Is that how the client counts, or should each period start the day after the previous one ends?
  Answer:
- **Q2. Exactly 20 days present:** 1 casual leave or 2? (The client's salary Excel gives 2: more than 19 → 2, more than 14 → 1.)
  Answer:
- **Q3. Payroll window.** Should salary (loss of pay, paid days) use the same 20th-based window, or does it apply only to casual leave?
  Answer:
- **Q4. What counts as "present":** only days actually worked, or also weekly offs/Sundays, holidays and approved leave days? Half day = 0.5?
  Answer:
- **Q5. Month probation ends:** start earning from the next full period, or count the days after probation in that same period?
  Answer:
- **Q6. Leave year and carry-forward:** is the leave year January–December? Does unused casual leave still carry forward with no limit?
  Answer:
- **Q7. Existing balances:** for employees already given the 12-day lump this year, should we remove it and recalculate from attendance, or leave this year as is and start the new rule next year?
  Answer:

**Staff IDs**

- **Q8. Employee ID example.** The example given was `E0304001`. In the app's format, March 2026 is `E0326001` (month `03`, year `26`). Is MM + YY correct, or does `04` mean something else?
  Answer:
- **Q9. Worker renumbering and biometric devices.** Workers punch on the biometric devices with their old IDs. When they are renumbered to `W1`, `W2` …, should we update the device user IDs (fingerprints stay, only the ID changes), or keep the old ID on the device and map it in the app?
  Answer:
- **Q10. Worker ID format.** `W1` or `W-1`? Start at `W1` for the first existing worker (in what order: joining date?), or only for new workers?
  Answer:
- **Q11. Temporary staff** (`E-001`): still needed, or is everyone either an employee or a worker?
  Answer:

**Workers**

- **Q12. Worker pay basis:** monthly salary (÷ days in month × days present) or a daily wage × days present?
  Answer:
- **Q13. Worker deductions:** do PF, ESI and professional tax apply to workers?
  Answer:
- **Q14. Weekly offs and holidays for workers:** paid or unpaid?
  Answer:
- **Q15. Other attendance rules for workers:** do late marks, half days and the Sunday full-day rule apply, or only present/absent?
  Answer:
- **Q16. Payslip switch:** one switch for all workers, or per branch/project?
  Answer:
- **Q17. Who raises a worker's attendance correction?** Do workers log in to the app/mobile app themselves, or does the site Project Manager or HR raise it for them? Who approves: Project Manager only, or Project Manager then HR?
  Answer:
- **Q18. Limit on corrections:** is there a maximum number of correction requests per worker per month?
  Answer:

**Login**

- **Q19. WhatsApp account:** does the client have a WhatsApp Business API account (Meta directly, or a provider such as Gupshup, Interakt, Twilio)? If not, who will set it up and pay for the messages?
  Answer:
- **Q20. Fallback:** if WhatsApp doesn't arrive, should the OTP also go by SMS (needs an SMS provider and DLT registration) or email?
  Answer:
- **Q21. Password for mobile users:** OTP-only login every time, or OTP the first time and then a password/PIN?
  Answer:
- **Q22. Who gets mobile login:** workers only, or employees too (any user with a mobile number)?
  Answer:
- **Q23. Workers without email:** confirm that many workers have no email, so the app must allow a mobile number only.
  Answer:
- **Q24. Shared phones:** can two people share one mobile number (e.g. family phone)? If yes, mobile-number login needs an extra step to choose the person.
  Answer:

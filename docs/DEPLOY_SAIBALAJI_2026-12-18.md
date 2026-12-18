# Deploying the 18 Dec 2026 release to the Sai Balaji server

This release is on `main` of https://github.com/shivasurya-1/sai_balaji. It contains the payroll work done to the
client's salary sheet and the merged `onboarding` branch (17 Dec). The general server setup (services, `.env`, nginx,
devices) is in `docs/SERVER_SETUP_SAIBALAJI.md`; this page covers only this release.

No new `.env` values are needed.

## 1. Before you start

- Take a database backup: `pg_dump -Fc <database> > before_2026-12-18.dump`. There is no automatic rollback.
- Celery **beat** must be running after the deploy. Three daily jobs in this release depend on it:
  - probation auto-confirm, at 02:10
  - joining-promise reminders, at 06:10
  - due branch transfers

## 2. Code, migrations, build

```bash
cd <app folder>
git fetch origin && git checkout main && git pull --ff-only
cd backend
venv/bin/pip install -r requirements.txt
venv/bin/python manage.py migrate --noinput
venv/bin/python manage.py collectstatic --noinput
cd ../frontend && npm ci && npm run build
# restart: web, celery worker, celery beat, device listener, frontend
```

New migrations:
- accounts `0244`–`0247` (`0247` merges our `0244`–`0246` with the onboarding branch's `0244`–`0246`)
- attendance `0061`
- hrms `0063`
- payroll `0058`, `0059`
- performance `0015`
- platform_core `0024`, `0025`. `0025` switches off Expense claims, Timesheets and Referrals.

## 3. Organisation structure and approval rules

Run every command first without saving: `--dry-run` for the setup commands, and no `--apply` for the prune command.

```bash
cd backend
# Only if an older setup_saibalaji ran on this server before: remove MEP LLP and the Branch Manager seats.
# It removes vacant seats only, and stops without changing anything if someone holds one of them.
venv/bin/python manage.py prune_saibalaji_structure            # report only
venv/bin/python manage.py prune_saibalaji_structure --apply

venv/bin/python manage.py setup_saibalaji --dry-run
venv/bin/python manage.py setup_saibalaji
```

`setup_saibalaji` only adds what is missing, so edits made in Settings survive a re-run. After it runs, each branch is
set up as follows:

| Branch | Regional Admin | Branch HR |
|---|---|---|
| Bengaluru | 2 | 1 (own branch) |
| Mumbai | 1 (own branch) | 1, covering Mumbai and Pune |
| Pune | 1 (own branch) | none (Mumbai's Branch HR covers it) |

- There are no Branch Manager seats.
- MEP LLP no longer exists; its sites are under Head Office.
- The approval groups are the client's table, plus "Executive Director": the ED's leave is approved automatically, with
  no approver.

## 4. Payroll rules (no people)

```bash
venv/bin/python manage.py setup_saibalaji_payroll --dry-run
venv/bin/python manage.py setup_saibalaji_payroll
```

The command sets:

- **Attendance:** checked by HR only, with no manager approval and no notifications.
- **Pay periods:** run back to back with a lead of 11 days. December pay covers 20 Nov to 20 Dec.
- **Day's pay:** one day's pay is based on calendar days.
- **Statutory:** PF, ESI and PT are worked on earned pay.
- **Rounding:** to the nearest rupee.
- **Income tax:** entered by hand.
- **Payslips:** issued only on request.
- **Performance hold:** 10%.
- **PF:** 12%, with a 25,000 ceiling.
- **Salary structures:** three, following the salary sheet. Monthly CTC = Gross + employer PF + employer ESI.
  - Head Office: Basic 60, HRA 20, Allowances 10, Other 10
  - Non-Technical
  - No PF / ESI
- **Branch PF config:** for any branch that has none, PF 12% on Basic. An existing config is left as it is.
- **Telangana PT slabs:** only if none are set.

## 5. Demo employees and a demo payroll (demo/UAT server only, never production)

The demo creates 18 invented employees (`*.paydemo@example.com`) in a separate branch, "Payroll Demo - Employees". It
also adds four loans and computes the December payroll up to "Payslips generated", without marking it paid. Every
payslip is compared with the salary sheet's formulas, and the command prints a table that should end
`18 of 18 payslips match`.

```bash
venv/bin/python manage.py seed_payroll_demo --confirm-demo-server --password '<choose a demo password>'
```

- To run it again for a fresh payroll, first cancel or delete the demo cycle, which has the note
  `SAIBALAJI-PAYROLL-DEMO`.
- Demo employees joined on 1 Apr 2026, which is more than 200 days ago. To confirm them straight away instead of
  waiting for the 02:10 job:

```bash
venv/bin/python manage.py shell -c "from apps.hrms.services_probation_confirm import confirm_after_probation; print(confirm_after_probation())"
```

## 6. Check after deploying

Sign in as Admin and check each of these:

1. **Payroll → Payroll Demo cycle, Approval step** (attendance is "HR only"):
   - A new run stops at Approval and waits. Admin or HR sees each employee's attendance for the period, opens a
     person to change a day (with a reason; every change is logged), then presses **Submit attendance**.
   - Nobody else is asked or notified. Until it is submitted, the run cannot go on to Earnings & Deductions.
   - The demo seed submits the demo cycle's attendance as HR, so the demo run shows "Submitted by …".
2. **Payroll → Payroll Demo cycle, later steps:**
   - The Validation and Payslips steps have **Download salary statement (Excel)**.
   - The loan recovery card shows the 10,000 / 5,000 / 2,000 recoveries.
3. **Settings → Payroll Configuration → Payroll Run Settings:** "HR only" is selected and readable.
4. **Settings → Approval Rules:** "Rules per group of employees" lists 12 groups, with "Executive Director" first.
5. **Settings → Optional Modules:** Expense claims, Timesheets and Referrals are off.
6. **The employee page:**
   - It has **Transfer branch** (Head Office HR / Admin only) and **Joining promises**.
   - The salary is entered as **Monthly CTC**, with the take-home box.
7. **Hire form:** Employment step → Monthly CTC, PF yes/no, ESI. The Review step lists what is still missing.
8. **Sign-in:** everyone is asked to sign in again once, because the cookies were renamed.

## 7. Still open

- Security-architect review, then auditor review, of the sign-in, access-scope and Aadhaar changes from the onboarding
  branch (`CLAUDE.md` rule 2).
- A chartered accountant should confirm the EPS wage ceiling: one client sheet uses 15,000, another 25,000.
- Fingerprints are enrolled on each device separately: a branch transfer or an extra punch location needs enrolment on
  the new device.
- The leave types `casual`, `lwp` and `maternity` must exist under Settings → Leave Policy for the leave rules to attach.

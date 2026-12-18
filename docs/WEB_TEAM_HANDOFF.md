# Sai Balaji HRMS: web team handoff

As of 2026-12-17. Repo: `shivasurya-1/sai_balaji`. Latest work: branch `onboarding` (made from `main`, not merged yet).

One backend task is open (task 2, needed by the mobile app: see `docs/MOBILE_APP_HANDOFF.md`). Task 1 is done. Follow `CLAUDE.md` for every change: `success()`/`error()` envelope, `db_table`,
`created_at`/`updated_at`, `__str__`, no new `choices=` (run `python scripts/check_no_new_choices.py` from `backend/`), endpoint
paths in `frontend/lib/api/endpoints.ts`, data fetching through `useFetch`.

| # | Task | Size | Blocked on |
| --- | --- | --- | --- |
| 1 | Employee "My loans and EMIs" API (+ web card) | Done 15 Dec 2026 | - |
| 2 | Push notifications to the mobile app (backend) | About 1 day with tests | A Firebase project from Sai Balaji |

## Task 1: My loans and EMIs (done 15 Dec 2026)

Employees see their own recorded loans under My Workspace → Payslips: `GET /api/payroll/my-loans/` and
`GET /api/payroll/my-loans/<uuid>/statement/` (PDF). How loans work now is described below.

## What changed on 17 Dec 2026 (branch `onboarding`)

### Hiring and onboarding
- **Promises made at joining.** On the Review step of the hire form, HR notes what was promised (pay rise, change of work location,
  promotion, other) and after how many months. HR and Admin are reminded 10 days before the date and again on the day
  (`JOINING_PROMISE_REMINDER_DAYS`; task `remind_joining_promises`, 06:10 daily, needs Celery beat). Open promises show on the
  Employees page and the Admin and HR dashboards, and can be added later from the employee drawer.
  - Needs `employees.edit`, limited to the employees in that person's scope. Nobody sees a promise made to themselves, and employees
    never see them in the app. The text is stored encrypted.
  - API: `GET/POST /api/joining-promises/`, `POST /api/joining-promises/<uuid>/decision/`.
- **Family members and nominees** now have a contact number, an Aadhaar number (stored encrypted, only ever sent masked) and an Aadhaar
  card file. Rules: `services_family_identity.py`. The file stays on the family member, never among the employee's own documents.
- **Bank passbook (first page)** is a new mandatory onboarding document.
- **Hire form:** clicking outside asks whether to save as draft, discard or keep editing; old unsaved data no longer comes back; error
  messages say which step and field to fix.

### Projects
- **Bulk import of workers** into a project from Excel, with a sample file: `POST /api/projects/<uuid>/workers/import/`,
  `GET /api/projects/<uuid>/workers/import/sample/`. Code: `services_project_site_import.py`, `WorkersImportModal.tsx`.
- Assigning a shift and the worker counts on the shift cards are fixed.

### Reviews
- Probation reviews only cover people who joined on or after a start date (`ReviewSettings.probation_reviews_from`, 17 Dec 2026 by
  default, changed in Reviews -> Settings). Longer-serving employees no longer appear.

### Sign-in and security
- Sign-in cookies are now `sbhrms_*`. The old `royal_*` cookies are still read and are cleared at the next sign-in.
- `core/security_middleware.py` adds security headers and an origin check to the API.
- Token refresh is limited **per person**; missing or forged tokens are counted by IP address. Counting only by address would have
  blocked an office of about 30 people on one connection.
- New pages: `/privacy-policy`, `/security-policy`, `/terms`, `/cookie-policy`. Their wide tables scroll on phones.

### Migrations to run (17 Dec)
`accounts.0244_family_member_identity`, `accounts.0245_seed_bank_passbook_document_type`, `accounts.0246_joining_promises`,
`performance.0015_probation_reviews_from`. Applied on the dev database only.

### Still open (17 Dec)
1. Security-architect review, then auditor review, is needed before merging into `main` (sign-in, access scope and Aadhaar data changed).
2. Not yet checked signed in through a browser: hire form, family Aadhaar and passbook uploads, promises, worker import, probation list.
3. Two hire wizard tests fail, and failed before this work too: `test_upload_rejects_file_below_minimum_size` (a file below the minimum
   size is accepted) and `test_a_field_settings_mark_required_is_checked_on_started_rows`.
4. Nine older frontend tests fail because they are out of date: SettingsPage (4), useWorkStatus (2), ContactBrandingCard, BrandMark,
   useTimesheetQueue.
5. A promise added from the employee drawer shows on the Employees page card only after a reload.
6. `CLAUDE.md` section 9 still lists the old `royal_*` cookie names.
7. `scripts/check_no_new_choices.py` fails on `accounts.JoiningPromise.kind` and `.status`. Team decision: allow-list them (as was done for
   the review case states) or move `kind` to a LookupType. CI runs this check only on `New-AI` and `demo`.

## What changed on 15 Dec 2026

### Loans & Advances: Admin only
- Screen: Time & Pay → Loans & Advances (`/dashboard/loans`), and the loan card inside the payroll run.
- Management agrees the loan in person, then Admin records it. Recording it is the approval: the employee sees it from then on.
- Who: `apps/payroll/loan_access.is_loan_admin` = `settings.edit` **and** the payroll right. Use it for any new loan view. Head Office HR
  and branch HR get 403, including on the loan balances report.
- Nobody can change their own loan.
- `LOAN_REQUESTS_ENABLED` / `NEXT_PUBLIC_LOAN_REQUESTS_ENABLED` stay off, so the request endpoints answer 404.
- Admin can change a month's amount, record a repayment outside payroll, close a loan, cancel a wrong entry, and download the agreement,
  closure paper, statement and Excel. Proof and reason are optional. Each change is previewed first and refused if it exceeds the balance.

| Piece | Where (`backend/apps/payroll/`) |
| --- | --- |
| Schedule, changes, preview | `services_loan_schedule.py`, `services_loan_changes.py`, `services_loan_preview.py` |
| Transactions and totals; papers | `services_loan_statement.py`; `services_loan_documents.py` |
| Views | `views/loans.py`, `loan_actions.py`, `loan_documents.py`, `loan_extras.py` |
| Screens | `frontend/components/loans/`, `frontend/app/dashboard/loans/`, `ess/_components/MyLoansCard.tsx` |

### Payslips: structure only for employees
Employees see the months and the pay structure (names, no amounts) and request a copy. The API and the voice assistant send no figures
either while payslips are on request.

### Employee IDs
- Employee `E1124002`, worker `W1124001` (letter + joining MMYY + sequence for that month, E and W counted separately), temporary `E-001`.
- Set up in Settings → Employee ID. Issue IDs only through `apps/accounts/services_employee_id.py`.
- A temporary person who becomes an employee or worker gets a new ID from the **original** joining date; their records move with them.
- Temporary workers may or may not have payroll, but PF and ESI are never applied. "Worker" is a new employment type.
- The old range endpoints (`EmployeeCodeSeries`) still exist but no screen uses them.

### Biometric enrolment (from `main`, commit `4851af1`)
- Follows the protocol confirmed on a real device; details in `deploy/mosquitto/README.md` and
  `backend/apps/attendance/services_device_enroll_protocol.py`.
- A changed employee ID does not affect a device: devices use their own `device_user_id`.
- Restart the `run_device_mqtt` service after deploying.

### Migrations to run
`accounts.0243_employee_id_scheme_and_worker_type`, `payroll.0055_loan_terms_and_payments` (also freezes the interest of existing loans),
`payroll.0056_loan_payment_proof_optional`, `attendance.0060_device_enroll_protocol_confirmed`. All are applied on the dev database; run `python manage.py migrate` everywhere else.

### Where this code is
In `main` since the merge of branch `loan` (`7d3f18d`).

### Still open
1. Final settlement does not fill in the remaining loan balance; it must be typed. Head Office HR cannot look it up, so Admin has to give it.
2. The loan balances report shows principal only, so it differs from the loan screen when there is interest.
3. `POST /api/payroll/loans/<id>/foreclose/` still closes a loan without a payment record. No screen uses it.
4. Three loan lists are not paginated: `loans/<id>/transactions/`, `cycles/<id>/loan-recoveries/`, `my-loans/`.
5. Security-architect, auditor and CA reviews are pending for loans, employee IDs (PF/ESI) and payslips. They are needed before merge.
6. The new screens are in English only; translation is deferred.

## Task 2: Push notifications (backend)

**Today.** Every event (leave approved, regularisation decided, payslip ready and so on) already creates a row in
`Notification` (`backend/apps/notifications/models.py`, table `notifications`: `user`, `title`, `message`,
`notification_type`, `module`, `reference_id`, `is_for_approver`). The web shows them through
`/api/notifications/...` and a live WebSocket push (`_push_live` in `backend/apps/notifications/signals.py`). Nothing
sends them to a phone.

**Needs from Sai Balaji first:** a Firebase project (free) with Cloud Messaging on, and its **service account JSON**.
The JSON is a secret: it goes on the server and its path in `.env` (`FCM_SERVICE_ACCOUNT_FILE`), never in git. Add the
variable, blank, to `backend/.env.example`. With the variable blank, push is simply off and nothing else changes.

**Build:**

1. Model `PushDevice` in `backend/apps/notifications/models_push.py`:
   - Fields: `id` (UUID), `user`, `token` (unique), `platform` (`android` or `ios`, as a plain CharField with constants,
     no `choices=`), `app_version`, `last_seen_at`, `created_at`, `updated_at`.
   - `db_table = 'notification_push_devices'`, `__str__`, plus a migration.
   - The token is personal data; it is deleted when the user is deactivated.
2. Endpoints in `backend/apps/notifications/urls.py`:
   - `POST /api/notifications/devices/` `{token, platform, app_version}`: register, or move an existing token to this
     user (a phone that changes hands). Called after login and whenever Firebase rotates the token.
   - `DELETE /api/notifications/devices/` `{token}`: called on logout. Removes only the caller's own token.
   - Both need a signed-in user; no other permission.
3. Sender in `backend/apps/notifications/services_push.py` with a Celery task `send_push_for_notification(notification_id)`:
   - Use the FCM HTTP v1 API (the `firebase-admin` package; pin its version in `requirements.txt`).
   - Payload: `title`, `message` as the body, and data `{notification_id, module, reference_id, is_for_approver}`, so
     the app opens the right screen.
   - No personal data beyond what the notification already says. Never put PAN, Aadhaar, bank details or salary
     amounts in a push.
   - If Firebase answers that a token is invalid or unregistered, delete that `PushDevice`.
   - Retry other failures up to 3 times; log with `logging.getLogger(__name__)`; never `fail_silently`.
   - Respect the user's notification settings: `_notify` already skips disabled categories, so push only what was
     actually created.
4. Hook it up:
   - Most notifications go through `_notify` in `backend/apps/notifications/signals.py`. Call the task there, beside
     `_push_live`, with `transaction.on_commit`.
   - These places create notifications directly and must call it too:
     - `apps/accounts/models.py` (around lines 2360, 2377, 2417)
     - `apps/accounts/services_joining_notifications.py`
     - `apps/attendance/services_absence.py`
     - `apps/payroll/notifications.py`
     - `apps/platform_core/services_notifications.py`
   - Two places use `bulk_create`, which fires no signal: `notifications/signals.py` around lines 407 and 738. Send for
     those rows after the bulk insert.
   - A single post_save receiver is an alternative for the `.create()` calls, but the `bulk_create` ones still need
     explicit calls.
5. Tests in `backend/apps/notifications/tests_push.py`, with Firebase mocked:
   - Register, re-register and delete a token; another user cannot delete it.
   - A new leave decision queues one push per device of that user.
   - An invalid-token answer deletes the device.
   - With `FCM_SERVICE_ACCOUNT_FILE` blank, nothing is sent and nothing fails.
   - A disabled notification category sends no push.
6. Docs: add the device endpoints and the push payload to `docs/MOBILE_APP_HANDOFF.md` (replace open point 2), and the
   Firebase setup step to the deployment runbook.

**Mobile team's part (for reference, not this task):** add the Firebase SDK, ask the user's permission, register
the token after login and on refresh, delete it on logout, and open the screen named by `module` and `reference_id`
when a notification is tapped.

**Done when:** with a test Firebase project, approving a leave on the web shows a push on a test phone within a few
seconds; logging out stops pushes to that phone; all tests pass.

## Before you push

- Run the new tests plus `apps.payroll.tests_payslip_explain`, `apps.notifications` and the loan tests
  (`--keepdb`; the shared test database is slow).
- `npx tsc --noEmit` and `npx eslint` on changed frontend files.
- No `.env`, Firebase JSON or real employee data in any commit.

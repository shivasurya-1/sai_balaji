# Sai Balaji HRMS: web team handoff

As of 2026-12-02. Repo: `shivasurya-1/sai_balaji`, branch `main`.

Two backend tasks are open. Both are needed by the mobile app (see `docs/MOBILE_APP_HANDOFF.md`), and task 1 also
fills a gap on the web. Follow `CLAUDE.md` for every change: `success()`/`error()` envelope, `db_table`,
`created_at`/`updated_at`, `__str__`, no new `choices=` (run `python scripts/check_no_new_choices.py` from `backend/`), endpoint
paths in `frontend/lib/api/endpoints.ts`, data fetching through `useFetch`.

| # | Task | Size | Blocked on |
| --- | --- | --- | --- |
| 1 | Employee "My loans and EMIs" API (+ web card) | About 2 hours with tests | Nothing |
| 2 | Push notifications to the mobile app (backend) | About 1 day with tests | A Firebase project from Sai Balaji |

## Task 1: My loans and EMIs

**Why it is missing.** Loans came from the original code as an HR/admin payroll screen (Payroll → Loans & Advances),
and every loan read needs `payroll.view`. Employees can only request a loan and see the request's status
(`/api/payroll/my-loan-requests/`). Nobody can see their own running loan, EMIs paid or balance left.

**What exists and can be reused:**

| Piece | Where |
| --- | --- |
| Loan and EMI models: `EmployeeLoan` (principal, tenure, `monthly_installment`, `outstanding_balance`, status active/closed/foreclosed) and `LoanEmiSchedule` (`installment_number`, `due_date`, `emi_amount`, status pending/deducted/skipped/deferred, `deducted_in_cycle`) | `backend/apps/payroll/models_loan.py` |
| Serializers: `EmployeeLoanSerializer` (adds `recovered_amount`), `EmployeeLoanDetailSerializer` (adds `schedule`) | `backend/apps/payroll/serializers_loans.py` |
| HR views to copy the shape from | `backend/apps/payroll/views/loans.py` (`LoanListCreateView`, `LoanDetailView`) |
| Employee request views (same style, same file area) | `backend/apps/payroll/views/loan_requests.py` |
| Routes | `backend/apps/payroll/urls.py` (loans block, around line 188) |

**Build:**

1. Backend views in a new `backend/apps/payroll/views/my_loans.py`:
   - `GET /api/payroll/my-loans/`: the signed-in user's loans, newest first, paginated with `core.pagination.paginate`.
     Optional `?status=active|closed|foreclosed`.
   - `GET /api/payroll/my-loans/<uuid>/`: one loan with its EMI schedule.
   - Always filter `employee=request.user`. Another person's loan id returns 404, not 403.
   - `permission_classes = [IsAuthenticated, HasCompletedOnboardingStatus]`, the same as `my-loan-requests`.
     No `payroll.*` permission needed.
2. Serializer: a `MyLoanSerializer` built from the existing ones, **without** `employee`, `employee_name`,
   `employee_code` and `notes` (notes are HR's internal remarks). Add for the employee:
   - `emis_paid` (count deducted), `emis_left` (count pending or deferred)
   - `next_emi` (`due_date` and `emi_amount` of the first pending instalment, or null)
   - The detail adds `schedule` from `LoanEmiSerializer`.
3. Routes: add `my-loans/` and `my-loans/<uuid:pk>/` next to `my-loan-requests/` in `payroll/urls.py`.
4. Tests in `backend/apps/payroll/tests_my_loans.py` (synthetic `@example.com` users only):
   - An employee sees their own loans and schedule.
   - Another employee's loan gives 404 on the detail and is absent from the list.
   - `notes` and other employees' fields are not in the response.
   - `emis_paid`, `emis_left` and `next_emi` are correct after one instalment is marked deducted.
   - A user with no onboarding approval gets 403.
5. Web: on My Workspace → Requests, next to the existing loan request card
   (`frontend/app/dashboard/ess/_components/LoanRequestsCard.tsx`), add a "My loans" card. Each loan shows type,
   amount, EMI, paid and left, balance and next EMI; tapping opens the schedule. Add `API.payroll.myLoans` and
   `myLoanDetail` to `endpoints.ts`, a `useMyLoans` hook in `frontend/hooks/useLoans.ts`, and types in `frontend/types/`.
6. Update `docs/MOBILE_APP_HANDOFF.md` (Pay section and open point 3) with the two new endpoints.

**Done when:** an employee with a running loan sees it with the right balance and schedule on the web, the two
endpoints pass their tests, and no employee can read anyone else's loan.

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

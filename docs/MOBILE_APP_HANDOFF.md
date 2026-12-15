# Sai Balaji HRMS: mobile app handoff

As of 2026-12-15. Backend: `shivasurya-1/sai_balaji`, branch `main`.

The mobile app is for employees and the people who approve their requests. Admin, Head Office HR and payroll
management stay on the web only. The backend was adapted from the Royal HRMS / AIRA code, so some features an older
app may call were removed or switched off, and new ones were added. Section 2 lists what not to build, section 3 what
is new, sections 4 and 5 the screens and their APIs.

## 1. Who uses the app

| Role (permission preset) | In mobile? | What they do there |
| --- | --- | --- |
| Employee | Yes | Self-service (section 4) |
| Project Manager | Yes | Self-service + first-level leave approval, team attendance |
| Branch Admin | Yes | Self-service + branch leave and WFH approval |
| Regional Admin | Yes | Self-service + view-only branch data |
| Management | Yes | Self-service + company-wide views |
| Head Office HR | No | Payroll, second-level approvals, expenses, regularisation: web only |
| Admin / SuperAdmin | No | Settings, document sign-off, promotions: web only |

Roles are only starting points. An admin can add or remove any permission on any position, so **show or hide every
screen from the user's permission codes** (`permissions[]` in the login response), never from the role name.

## 2. Removed or switched off: do not build

| Feature | Status in Sai Balaji | What the API does now |
| --- | --- | --- |
| Clock in / out from the phone (GPS, web, voice) | Not allowed: attendance comes only from biometric thumb devices at branches and project sites | `POST /api/attendance/punch/` returns **403** when `biometric_only` is true. Read the flag from `GET /api/attendance/today/` and hide the punch button. |
| Face ID registration and face punch-in | Switched off | Submit/review routes are not mounted (404). Status reads still answer. |
| Assessments (My Assessments, tests) | Switched off | `/api/assessments/` is not mounted (404). |
| Timesheets and Work Status | Switched off | `/api/attendance/my-weekly-timesheet/`, `/api/attendance/timesheets/...` and `/api/dashboard/employee/projects` are not mounted (404). |
| Project Budgeting Sync | Removed | Endpoints deleted. |
| AIRA / Royal branding, "Powered by AIRA" | Removed | Product name is **Sai Balaji HRMS**. Take the company name and logo from `GET /api/company/public-branding/` (no login needed). |
| Comp-off grant | HR only | Employees see comp-off only as a balance line. |
| Document approvals, promotions, loan approval, payslip-request approval, tax-declaration approval, HR Help replies | HR / Admin only | Out of scope for mobile. |

The remote branch `origin/mobile` is an old snapshot of the web repo, not a mobile app. Do not build from it.

## 3. Added or changed: the app must support

| Change | What it means for the app |
| --- | --- |
| Biometric-only attendance | No punch button when `biometric_only` is true. Attendance view, calendar and regularisation still work. |
| Leave year | Balances and leave counts follow the company's leave year, not the calendar year. Read `leave_year_start_month` from `GET /api/leave/rules/`. |
| Leave types | CL (12 a year, no encashment), Emergency (taken from CL), Comp off, LOP. Read the list from `GET /api/leave/policy/`; never hard-code it. |
| Leave approval route | Project Manager (L1) → Head Office HR (L2). The app shows the stage; L2 is web only. |
| Regularisation route | Goes to Head Office HR. Employees submit from mobile; managers holding `attendance.view` and `attendance.create` can review L1. |
| Pay period | The 21st to the 20th, and Sunday is the weekly off. Show attendance by pay period where it matters. |
| Loans and salary advances | **View only** (changed 15 Dec 2026). Employees ask management directly and Admin records the approved loan on the web (Admin only, not HR), so the app must not offer a request form. Show each recorded loan with its balance, plan and payment timeline. |
| Expense payment status | New fields on each claim: `paid_at`, `paid_by_name`, `payment_reference`, `paid_in_payroll`. Show "Paid on <date>, ref <reference>". Expenses are paid separately from the payslip by default. |
| Employee ID | Formats are `E1124002` (employee), `W1124001` (worker) and `E-001` (temporary). Treat it as text, keep the hyphen, and never use it as a permanent key: a temporary person gets a new ID on becoming an employee or worker. |
| Payslip signed copy on request | Employees **cannot view pay figures or download a payslip themselves** (15 Dec 2026). Show the pay structure (`salary_template`: names only) and the months; they request a copy and can open only the signed one HR issues. |

## 4. Employee screens and APIs

All paths are full paths. Unless noted, each needs only a signed-in, onboarded user. A user whose onboarding is not
approved gets 403 on most of them.

### Sign-in and account

| Screen | API |
| --- | --- |
| Login | `POST /api/login/` `{email, password}`. Body: `data.user` (id, full_name, employee_id, designation, branch, `must_change_password`, `onboarding_status`, `permissions[]`, `can_manage_team`, `can_manage_branch`). 401 wrong password, 403 locked (5 tries, 30 min). |
| Refresh | `POST /api/token/refresh/` with body `{"refresh": "<token>"}` |
| Logout | `POST /api/logout/` |
| Forgot password | `POST /api/forgot-password/` `{email}` → `POST /api/verify-otp/` `{email, otp}` returns `reset_token` → `POST /api/reset-password/` `{reset_token, new_password}` |
| Change password | `POST /api/change-password/` `{old_password, new_password}`. The user must sign in again afterwards. |
| My access | `GET /api/employees/me/access/` |

### Profile and documents

| Screen | API |
| --- | --- |
| My profile | `GET /api/employees/me/` |
| Edit profile | `PATCH /api/employees/me/` (needs `employees.edit_own_profile`; only emergency-contact fields) |
| Profile photo | `POST` / `DELETE /api/employees/me/photo/` |
| Employment letter (PDF) | `GET /api/employees/me/employment-letter/` |
| My approvers | `GET /api/employees/me/approvals/?workflow=leave` |
| My documents | `GET` / `POST` (multipart) `/api/document-submissions/`, `DELETE /api/document-submissions/<uuid>/` |
| Change bank or personal details | An HR Help request: fields from `GET /api/hr-help/change-fields/`, submit `POST /api/hr-help/requests/`. HR decides on the web. |
| My assets | `GET /api/onboarding/assets/` |

### Attendance

| Screen | API |
| --- | --- |
| Today (status, `biometric_only` flag) | `GET /api/attendance/today/` |
| My shift | `GET /api/attendance/my-shift/` |
| Calendar, stats, summary | `GET /api/attendance/calendar/?month=&year=`, `/api/attendance/stats/`, `/api/attendance/summary/` (422 on a bad query) |
| Recent punches (from devices) | `GET /api/attendance/recent-punches/` |
| Regularisation request | `POST /api/attendance/correction/` `{date, punch_type: IN|OUT|BOTH, correct_in_time, correct_out_time, reason, notes}`. 201 created, 409 duplicate. |
| My regularisations | `GET /api/attendance/corrections/my/` |
| Work from home | `GET` / `POST /api/wfh/requests/`, `GET` / `PATCH /api/wfh/requests/<id>/` (cancel), saved places `GET` / `POST /api/wfh/saved-locations/` |

### Leave

| Screen | API |
| --- | --- |
| Balances | `GET /api/leave/balance/` |
| Leave types | `GET /api/leave/policy/` |
| Leave year | `GET /api/leave/rules/` |
| Apply | `POST /api/leave/requests/` |
| History | `GET /api/leave/requests/` |
| Detail / cancel | `GET /api/leave/requests/<id>/`; cancel with `PATCH` while pending |
| Stats, calendar | `GET /api/leave/stats/`, `GET /api/leave/calendar/` |
| Holidays | `GET /api/leave/holidays/?year=&month=` |

### Pay

| Screen | API |
| --- | --- |
| My payslips | `GET /api/payroll/my-payslips/` (needs `payroll.view_own`). With `access: "on_request"` each month has only dates, paid days and `request`; there are no amounts. |
| Payslip PDF | Not for employees: `GET /api/payroll/my-payslips/<uuid>/pdf/` answers 403 while payslips are on request. Do not show a download button. |
| Acknowledge | `POST /api/payroll/my-payslips/<uuid>/acknowledge/` |
| Request signed copy | `POST /api/payroll/my-payslips/<uuid>/request/`; list `GET /api/payroll/my-payslip-requests/`; file `GET /api/payroll/my-payslip-requests/<uuid>/file/` |
| Form 16 | `GET /api/payroll/my-payslips/form16/<fy_start_year>/pdf/` |
| Payslip query | `POST /api/payroll/queries/` |
| Tax declaration | `GET /api/payroll/tax-declarations/schema/`, `GET` / `PATCH /api/payroll/tax-declarations/me/`, `POST /api/payroll/tax-declarations/me/submit/` |
| My loans | `GET /api/payroll/my-loans/`: each loan with `totals` (payable, paid, left, next_due_date, next_amount, months_missed), `schedule` and `transactions` (the payment timeline). Statement PDF: `GET /api/payroll/my-loans/<uuid>/statement/`. `my-loan-requests/` answers 404 while loan requests are switched off. |


### Expenses

| Screen | API |
| --- | --- |
| Submit claim | `POST /api/expenses/` (multipart; at least one bill in `receipts[]`) |
| My claims | `GET /api/expenses/?status=&category=` |
| Detail (with payment status) | `GET /api/expenses/<expense_number>/` |
| Edit pending claim | `PATCH /api/expenses/<n>/` (adds bills) or `PUT` (replaces bills) |
| Delete claim / one bill | `DELETE /api/expenses/<n>/` or `DELETE /api/expenses/<n>/?receipt_id=` |
| Categories, statuses | `GET /api/expenses/categories/`, `GET /api/expenses/status/` |

### Requests, help, exit

| Screen | API |
| --- | --- |
| My requests (combined list) | No single endpoint. Merge: leave requests, WFH requests, `/api/attendance/corrections/my/`, `/api/expenses/`, `/api/hr-help/requests/`, `/api/payroll/my-loan-requests/`. |
| HR Help tickets | `GET` / `POST /api/hr-help/requests/`, `GET` / `PATCH /api/hr-help/requests/<uuid>/` |
| Resignation | Types `GET /api/separation/types/`, reasons `GET /api/separation/reasons/`; submit `POST /api/separation/requests/`; view `GET /api/separation/requests/<id>/`; withdraw `PATCH` with `{"action": "cancel"}` |

### Home, notifications, announcements

| Screen | API |
| --- | --- |
| Home dashboard | `GET /api/dashboard/employee/` and `.../kpis/`, `.../leave-balances/`, `.../action-items/`, `.../recent-requests/`, `.../attendance-summary/`, `.../attendance-status/` |
| Notifications | `GET /api/notifications/`, `GET /api/notifications/unread-count/`, `PATCH /api/notifications/<id>/read/`, `PATCH /api/notifications/read-all/`, settings `GET` / `PATCH /api/notifications/settings/` |
| Announcements | `GET /api/announcements/`, `GET /api/announcements/<id>/`, `POST .../react/`, `POST .../view/`, attachment `GET .../attachments/<uuid>/download/` |
| Birthdays | `GET /api/dashboard/birthdays/mine/`, `GET /api/dashboard/employee/birthdays/today/` |

## 5. Approver screens (Project Manager, Branch Admin)

Show each tab only when the user holds its permission. Approving one's own request is always refused.

| Item | List | Decide | Permission |
| --- | --- | --- | --- |
| Leave (L1) | `GET /api/leave/requests/?scope=team` | `POST /api/leave/requests/<id>/approve/` `{action: approve|reject, remarks}` | `leave.approve` |
| Work from home | `GET /api/wfh/requests/?scope=team` | `POST /api/wfh/requests/<id>/approve/` `{action}` | `wfh.approve` |
| Regularisation (L1) | `GET /api/attendance/corrections/` | `PATCH /api/attendance/corrections/<uuid>/review/` `{action, remarks}` | list `attendance.view`, decide `attendance.create` |
| Separation stage | `GET /api/separation/requests/?scope=team` | `POST /api/separation/requests/<id>/stages/<stage_id>/action/` | `separation.approve` or named stage approver |
| Team view | `GET /api/dashboard/manager/` | — | `can_manage_team` |

Expense approval belongs to Head Office HR in Sai Balaji, so it is not in mobile. If it is ever needed: `PATCH
/api/expenses/<n>/` with `{status: "approved"|"rejected"}` (`expenses.approve`). The web constant
`/expenses/<id>/approve/` has no backend route; do not use it.

## 6. API conventions

- **Base URL:** the server's `/api/` (one installation per company).
- **Auth header:** send `Authorization: Bearer <access token>` on every call. Access tokens last 15 minutes, refresh
  tokens 7 days; refresh tokens rotate and the old one is blacklisted.
- **Where the tokens come from (needs a backend decision):** login and refresh return the tokens only as `Set-Cookie`
  headers (`royal_access_token`, `royal_refresh_token`), never in the body. A native app can read those headers, but
  a small mobile login variant that returns them in the body would be cleaner. Logout and change-password blacklist
  only a refresh token sent as a cookie, so a Bearer-only app should also send the refresh token as that cookie on
  logout.
- **Response envelope:** success `{"status": "success", "message": "...", "data": ...}`; error
  `{"status": "error", "message": "...", "data": {field errors}}`. Show `message` to the user.
- **Status codes:** 400 validation, 401 signed out or expired (refresh, then retry once), 403 not allowed (includes
  punch when biometric-only, and onboarding not finished), 404 not found or switched-off feature, 409 conflict
  (duplicate or wrong state), 422 bad query parameters.
- **Pagination:** `?page=&page_size=` (default 20, max 100). `data` = `{count, page, page_size, total_pages, results}`.
- **Files:** PDFs and attachments come back as the file itself, with no envelope.
- **Rate limits:** 3,000 requests an hour per user; login 200 an hour.
- **Uploads:** 5 MB per file, whitelisted types only.
- **Feature flags:** only `biometric_only` is exposed (in `/api/attendance/today/`). Face ID, Assessments and
  Timesheets are off; treat a 404 on their routes as "not available".

## 7. Open points

1. **Mobile tokens:** decide between reading `Set-Cookie` headers and adding a mobile login that returns tokens in
   the body. Backend change, about half a day.
2. **Push notifications:** not built yet; until then the app polls `/api/notifications/unread-count/`. The web team
   is building the backend (device registration and Firebase sending): task 2 in `docs/WEB_TEAM_HANDOFF.md`, which
   also lists the app's part.
3. **My loans and EMIs:** done 15 Dec 2026; see My loans above. There is no separate detail endpoint: the list carries the schedule and timeline.
4. **Baseline permissions:** confirm in Settings that every employee holds `payroll.view_own` (payslips, Form 16)
   and that Project Managers who review regularisation hold `attendance.view` and `attendance.create`.
5. Test every screen against a test server with synthetic `@example.com` employees, never real employee data.

# Sai Balaji HRMS: production server setup

For the person setting up the production server. Code: `github.com/shivasurya-1/sai_balaji`, branch `main`.
Stack: Django backend (Python 3.13) + Next.js frontend + PostgreSQL + Redis (Celery worker and beat) + nginx with TLS.

Secrets (passwords, keys, tokens) are never written in this file or committed to git. They go only in `backend/.env` on the
server, with file permissions limited to the service user.

## 0. Before you start

- **Use a fresh, empty production database.** The current test server holds test hires and test data; do not carry
  them into production.
- Take a `pg_dump` before every `migrate` on a database that has real data. There is no automatic rollback.
- Never run the demo commands on production: `seed_saibalaji_demo`, `seed_saibalaji_branches`, or any `seed_demo_*` /
  `seed_dummy_*` command. They create invented people.

## 1. Code and backend

```bash
git clone https://github.com/shivasurya-1/sai_balaji.git   # or git pull on main
cd sai_balaji/backend
python3.13 -m venv venv && venv/bin/pip install -r requirements.txt     # boto3 is new in this release
cp .env.example .env    # then fill it in (section 2)
venv/bin/python manage.py migrate --noinput
venv/bin/python manage.py collectstatic --noinput
```

Run the backend as services (systemd): the web app, `celery worker`, `celery beat`, and the device listener (section 6).
Use an ASGI server (daphne or uvicorn) for the web app: live notifications use WebSockets on `/ws/notifications/`, and
nginx must pass the `Upgrade` headers for that path.

Frontend: `cd frontend && npm ci && npm run build`, run with `npm start`, with `NEXT_PUBLIC_API_URL` set to the
backend's public https URL at build time.

## 2. `backend/.env` (production values)

| Setting | Value |
|---|---|
| `DEBUG` | `False` |
| `SECRET_KEY` | a new long random value |
| `ALLOWED_HOSTS` | the backend host name(s) |
| `CORS_ALLOWED_ORIGINS` | exactly ONE entry: the https frontend address (email links fall back to it) |
| `DATABASE_URL` / `REDIS_URL` | production PostgreSQL and Redis |
| `ATTENDANCE_BIOMETRIC_ONLY` | `True` (attendance only from the thumb devices; no app or web punch) |
| `FILE_STORAGE` | `imagekit` for now, with the `IMAGEKIT_*` keys (section 3) |
| `DEVICE_*` | from section 6; the enrol key, org id and punch token come from Surya, not from this file |
| `DEVICE_USER_ID_START` | `1000` |

SMTP is set in the app (Settings), not in `.env`.

## 3. Document storage: ImageKit for now

For now, uploads stay on **ImageKit** (`FILE_STORAGE=imagekit`). Fill in `IMAGEKIT_PUBLIC_KEY`, `IMAGEKIT_PRIVATE_KEY` and
`IMAGEKIT_URL_ENDPOINT` in `.env`; Surya will send these separately. Sensitive documents are stored as private files and only
open through links that expire after 2 hours.

**Later: self-hosted storage.** The code also supports any S3-compatible store (`FILE_STORAGE=s3` with the `S3_*`
settings in `.env.example`): two buckets, `hrms-private` (never public) and `hrms-public` (photos and logos). If MinIO is
used, note that its free community edition is archived (no official binaries or images, no security fixes); Garage or
SeaweedFS are maintained alternatives. Switching later only applies to new uploads; files already on ImageKit stay there
unless they are copied across.

## 4. Organisation structure (no people)

```bash
venv/bin/python manage.py setup_saibalaji --dry-run    # shows what it would create, saves nothing
venv/bin/python manage.py setup_saibalaji              # builds it
```

It creates, from `backend/apps/accounts/seed_data/saibalaji_production.json`:
- the company;
- 3 regions;
- 5 branches;
- 45 org units with 309 **vacant** seats (role preset and data scope);
- 92 projects (33 ongoing, 59 completed).

It also applies the client's rules: Casual Leave only (plus unpaid leave and maternity leave), a 200-day probation,
and the PDF extra-CL slabs (21–26 present days → 2 extra CL, 15–20 → 1). Leave goes to the site Project Manager, then HR.

It creates **no** users, salaries, project managers or site workers. It is safe to run again: it only adds what is
missing.

## 5. First superadmin

```bash
venv/bin/python manage.py createsuperuser     # asks for email, full name and password
```

Keep the credentials in a password manager; do not send them over chat. Then sign in and set, in Settings:
- Company: Portal URL = the https frontend address, and the logo.
- Email (SMTP), then send a test mail.
- Check the approval rules: Leave = Project manager of the site → HR partner.

## 6. Biometric devices

Follow `deploy/mosquitto/README.md`. In short:
- **MQTT broker:** Mosquitto on 1883, with the ACL and password file from that folder.
- **Device listener:** the `run_device_mqtt` service (`deploy/mosquitto/aira-device-mqtt.service`; adjust the user and
  paths). Restart it after each deploy.
- **Punch endpoint:** nginx answers for `attendanceinfo.petpooja.com` on 443 (a self-signed certificate is fine) and
  proxies `/push_punch_data` to Django. Either add `attendanceinfo.petpooja.com` to `ALLOWED_HOSTS`, or have nginx send
  the site's own name (`proxy_set_header Host <site domain>;`). Without one of these, Django answers 400 and no punch
  is saved.
- **The site domain is not used by the devices.** Their firmware has the two Petpooja names built in, so the devices
  need this server's real public IP (not a CDN or proxy address).
- **At each site:** the router's DNS points `payrollmq.petpooja.com` and `attendanceinfo.petpooja.com` to this server's
  public IP. Then power-cycle the device.
- **Firewall:** open 1883 and 443 to the sites' IPs only, where they are static.

Test with ONE device at ONE site first:
1. It appears under Settings → Biometric Devices as "connected but not registered".
2. Add it, and register one person.
3. That person punches in and out, and the attendance appears.

Only then move the other sites.

## 7. After every deploy

```bash
pg_dump ... > backup_before_<date>.sql        # when the database holds real data
git pull && venv/bin/pip install -r requirements.txt
venv/bin/python manage.py migrate --noinput && venv/bin/python manage.py collectstatic --noinput
cd ../frontend && npm ci && npm run build
# restart: web, celery worker, celery beat, device listener, frontend
```

Check:
- sign in works;
- uploading a document and opening it works;
- a device heartbeat updates "last seen".

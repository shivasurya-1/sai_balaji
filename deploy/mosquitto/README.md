# Biometric devices: pointing them at this HRMS

The Wi-Fi thumb devices (Petpooja Payroll hardware, firmware 2.28) use **two** host names:

- `payrollmq.petpooja.com` — **plain MQTT on TCP 1883**: configuration, fingerprint enrolment and ~15 s heartbeats.
- `attendanceinfo.petpooja.com` — **HTTPS on 443**: the actual punches (`POST /push_punch_data`). The device does
  **not** verify the TLS certificate, so a self-signed certificate for that host name is accepted.

To make a device report to this HRMS instead, with no change to the device, both names are pointed at the HRMS server
(per site, in the site router's DNS/DHCP), and the HRMS runs a broker and the punch endpoint.

## 1. MQTT broker (heartbeat, enrolment)
Install Mosquitto (`sudo apt install mosquitto mosquitto-clients`), copy `mosquitto.conf` and `hrms-devices.acl.example`
as described inside them, and create the password file with two users: the login the devices have built in, and a
separate one for the HRMS listener.

Then set `DEVICE_MQTT_HOST=127.0.0.1`, `DEVICE_MQTT_USERNAME`, `DEVICE_MQTT_PASSWORD` in `backend/.env`, install
`aira-device-mqtt.service`, and restart it after each deploy (next to `aira-celery.service`).

## 2. Punch endpoint (HTTPS)
The device POSTs to `https://attendanceinfo.petpooja.com/push_punch_data`. On the HRMS server, the web front (nginx)
must answer for that host name on 443 with a certificate (self-signed is fine — the device ignores it) and proxy
`/push_punch_data` to Django, which already serves it (`config/urls.py` → `PetpoojaPunchIngestView`). The device sends
a fixed `access_token` header; put that value in `DEVICE_PUNCH_ACCESS_TOKEN` to reject anything else, or leave it blank
to accept any token (the device is still identified by its MAC).

## 3. Each site (DNS)
In the site's Wi-Fi router, make **both** `payrollmq.petpooja.com` and `attendanceinfo.petpooja.com` resolve to the
HRMS server's public IP (static DNS entries, or point the router's DHCP DNS at a resolver we control that answers those
two names). Power-cycle the device. It appears under **Settings → Biometric Devices → "Devices connected but not
registered"**; click **Add**, give it a name and choose its branch or project site.

## 4. Firewall
Open 1883 and 443 only to the sites' public IPs where they are static. MQTT (1883) is unencrypted, and the device
ignores the punch certificate, so keep both ports as narrow as the sites allow.

Rolling back a site: remove the two router DNS entries and power-cycle the device; it goes back to Petpooja's servers.

## Status
- **Heartbeat / online status:** working (`run_device_mqtt`).
- **Punches:** working (`/push_punch_data`). The record's `f` flag (in/out) is not yet confirmed, so IN/OUT is derived
  by toggling from the person's last punch of the day; revisit once its meaning is known.
- **Fingerprint enrolment from our server:** built (Settings → Biometric Devices → a device's thumbs → add a person →
  **Register on device**). It publishes the captured MQTT command sequence and tracks progress from the device's
  replies. It needs `DEVICE_ENROLL_CONFIG_KEY` and `DEVICE_ORG_ID` set in `.env`, and it has only been built from ONE
  capture — **verify it end-to-end against a real device before relying on it**; until then, the Attendo admin app
  still works and its result is recorded here.

## Security notes for the client
- Any holder of the devices' shared MQTT login can command any device and read back the **site Wi-Fi password** (the
  device returns it in clear in its "Ready for Configuration" reply). This is a weakness in the vendor's design; worth
  raising with Petpooja.
- MQTT is unencrypted and the punch TLS certificate is not verified by the device; both are mitigated by restricting
  the ports to known site IPs, not by the devices themselves.

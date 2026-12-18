#!/usr/bin/env python
"""
TEST DATA ONLY: create 9 dummy staff employees at the location of a biometric device, so their fingers can be registered
on that device and their punches tested end to end.

Each person gets:
  - an employee ID from the installation's own scheme (E + joining month/year + number), as a real hire does;
  - master branch = the device's branch (or, for a device at a project site, the site's branch);
  - for a device at a project site, that site as an extra punch location, so the device accepts them;
  - an @example.com email, NO usable password (nobody can log in until HR resets it), status Active;
  - no seat, no salary and no payroll set-up.

Running it twice does nothing new: anyone whose email already exists is skipped.

Run from the backend folder (venv active):
    python scripts/create_dummy_device_staff.py                      # preview only, saves nothing
    python scripts/create_dummy_device_staff.py --apply              # create them
    python scripts/create_dummy_device_staff.py --device CODE --apply  # when there is more than one device

To remove them later: delete the users whose email ends with  .dummy@example.com  (Django admin or shell).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django  # noqa: E402

django.setup()

from django.db import transaction  # noqa: E402
from django.utils import timezone  # noqa: E402

from apps.accounts.models import User  # noqa: E402
from apps.accounts.services_employee_id import issue_employee_id  # noqa: E402
from apps.attendance.models_device import AttendanceDevice  # noqa: E402
from apps.attendance.services_device_push import device_serves  # noqa: E402
from apps.hrms.models_punch_location import EmployeePunchLocation  # noqa: E402

NAMES = ['Sharada', 'Deepika', 'Rajini', 'Venkat Reddy', 'Jaya Laxmi', 'Harika', 'Sravanti', 'Sukanya', 'Rajinikanth']
EMAIL_SUFFIX = '.dummy@example.com'
EMPLOYMENT_TYPE = User.EMPLOYMENT_TYPE_PERMANENT


def email_for(name: str) -> str:
    return name.lower().replace(' ', '.') + EMAIL_SUFFIX


def pick_device(code: str | None) -> AttendanceDevice:
    devices = AttendanceDevice.objects.filter(is_active=True).select_related('branch', 'project', 'project__branch')
    if code:
        device = devices.filter(code__iexact=code).first() or devices.filter(name__iexact=code).first()
        if device is None:
            sys.exit(f'No active device with code or name "{code}".')
        return device
    mqtt = list(devices.filter(protocol=AttendanceDevice.PROTOCOL_MQTT))
    if len(mqtt) == 1:
        return mqtt[0]
    listing = '\n'.join(f'  {d.code}  {d.name}' for d in devices) or '  (none)'
    sys.exit(f'Found {len(mqtt)} active thumb devices; say which one with --device CODE. Active devices:\n{listing}')


def create_one(name: str, device: AttendanceDevice, branch, project, today) -> User:
    """One dummy staff member at the device's location. password=None leaves the account with no usable password."""
    user = User.objects.create_user(
        email=email_for(name),
        password=None,
        full_name=name,
        employee_id=issue_employee_id(EMPLOYMENT_TYPE, today),
        employee_type=EMPLOYMENT_TYPE,
        date_of_joining=today,
        branch=branch.branch_name,
        branch_fk=branch,
        must_change_password=True,
        onboarding_status=User.ONBOARDING_COMPLETE,
        account_activated_at=timezone.now(),
    )
    if project is not None:
        EmployeePunchLocation.objects.create(employee=user, project=project)
    if not device_serves(user, device, today):
        raise SystemExit(f'Stopped, nothing saved: the device would not accept {name}\'s punches.')
    return user


def main() -> None:
    parser = argparse.ArgumentParser(description='Create 9 dummy staff at a biometric device location (test data).')
    parser.add_argument('--device', help='Device code (or exact name). Optional when there is only one thumb device.')
    parser.add_argument('--apply', action='store_true', help='Save. Without it, only shows what would be created.')
    args = parser.parse_args()

    device = pick_device(args.device)
    project = device.project
    branch = project.branch if project is not None else device.branch
    if branch is None:
        sys.exit(f'Device {device.code} has no branch or project site. Set its location in Settings -> Biometric Devices first.')
    where = f'project site {project.code} ({branch.branch_name})' if project is not None else f'branch {branch.branch_name}'
    print(f'Device: {device.code}  {device.name}  ->  {where}')

    today = timezone.localdate()
    existing = set(User.objects.filter(email__in=[email_for(n) for n in NAMES]).values_list('email', flat=True))
    todo = [n for n in NAMES if email_for(n) not in existing]
    for name in NAMES:
        print(f'  {"skip (exists)" if email_for(name) in existing else "create      "}  {name:<14} {email_for(name)}')
    if not args.apply:
        print(f'Preview only: {len(todo)} would be created. Run again with --apply to save.')
        return
    if not todo:
        print('Nothing to do.')
        return

    with transaction.atomic():
        created = [create_one(name, device, branch, project, today) for name in todo]

    for user in created:
        print(f'  {user.employee_id}  {user.full_name}')
    print(f'Created {len(created)} dummy staff at {where}. Register their fingers in Settings -> Biometric Devices.')


if __name__ == '__main__':
    main()

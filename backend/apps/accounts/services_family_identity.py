"""
Contact number, Aadhaar number and Aadhaar card file of a family member (a nominee is always a family member, so this covers
nominees too).

The number is stored encrypted and is only ever sent out masked. The file lives on the family member itself, never among the
employee's own documents: filed there as an "Aadhaar card" it would pass for the employee's.
"""
from __future__ import annotations

import re

from django.db import transaction

from apps.accounts.models import FamilyMember, HireAction, HireActionDocument
from apps.accounts.services_contact_change import ContactChangeError, normalise_mobile
from apps.accounts.services_hire_documents import _start_cleanup

AADHAAR_DIGITS = 12
_IDENTITY_FIELDS = ('contact_number', 'aadhaar_number')


class FamilyIdentityError(Exception):
    """A value that cannot be saved, with a message fit to show the user."""


def mask_aadhaar(number: str) -> str:
    return f'XXXX XXXX {number[-4:]}' if number else ''


def clean_identity(data: dict, name: str) -> dict:
    """The contact number and Aadhaar number present in `data`, ready to store. Both are optional and may be emptied.
    Raises FamilyIdentityError naming the person when one is not valid."""
    cleaned: dict[str, str] = {}
    for field in _IDENTITY_FIELDS:
        if field not in data:
            continue
        raw = str(data.get(field) or '').strip()
        cleaned[field] = raw and _CLEANERS[field](raw, name or 'A family member')
    return cleaned


def _clean_contact(raw: str, name: str) -> str:
    try:
        return normalise_mobile(raw)
    except ContactChangeError as exc:
        raise FamilyIdentityError(
            f"{name}'s contact number must be a 10-digit Indian mobile number that starts with 6, 7, 8 or 9."
        ) from exc


def _clean_aadhaar(raw: str, name: str) -> str:
    digits = re.sub(r'[\s-]', '', raw)
    if not (digits.isascii() and digits.isdigit() and len(digits) == AADHAAR_DIGITS):
        raise FamilyIdentityError(f"{name}'s Aadhaar number must be {AADHAAR_DIGITS} digits.")
    return digits


_CLEANERS = {'contact_number': _clean_contact, 'aadhaar_number': _clean_aadhaar}


def draft_family_problems(action: HireAction, draft: dict) -> list[str]:
    """What must be corrected in a hire draft's family list before hiring. A person without a name is not created, so details
    typed for them would be lost: that is reported instead."""
    with_file = set(_family_files(action).values_list('entry_ref', flat=True))
    problems = []
    for entry in draft.get('family_entries') or []:
        name = (entry.get('name') or '').strip()
        if not name:
            if any(entry.get(field) for field in _IDENTITY_FIELDS) or entry.get('id') in with_file:
                problems.append('the name of the family member whose contact or Aadhaar details you entered')
            continue
        try:
            clean_identity(entry, name)
        except FamilyIdentityError as exc:
            problems.append(str(exc).rstrip('.'))
    return problems


def _family_files(action: HireAction):
    return action.documents.filter(document_type=HireActionDocument.TYPE_FAMILY_AADHAAR)


def attach_draft_files(action: HireAction, members_by_entry: dict[str, FamilyMember]) -> None:
    """Moves each Aadhaar file uploaded in the Hire wizard onto the family member just created from the same entry. A file whose
    entry was removed has nobody to belong to and is deleted from storage."""
    orphans = []
    for document in _family_files(action):
        member = members_by_entry.get(document.entry_ref)
        if member is None:
            orphans.append(document.file.name)
        else:
            member.aadhaar_document.name = document.file.name
            member.aadhaar_document_name = document.file_name
            member.save(update_fields=['aadhaar_document', 'aadhaar_document_name', 'updated_at'])
        document.delete()
    if orphans:
        transaction.on_commit(lambda: _start_cleanup(orphans))


def store_aadhaar_file(member: FamilyMember, uploaded) -> None:
    """Saves a new Aadhaar file for this person; the one it replaces is removed from storage."""
    replaced = member.aadhaar_document.name
    member.aadhaar_document = uploaded
    member.aadhaar_document_name = uploaded.name[:255]
    member.save(update_fields=['aadhaar_document', 'aadhaar_document_name', 'updated_at'])
    if replaced and replaced != member.aadhaar_document.name:
        transaction.on_commit(lambda: _start_cleanup([replaced]))


def discard_aadhaar_file(member: FamilyMember) -> None:
    """Called when the person is removed from the list."""
    name = member.aadhaar_document.name
    if name:
        transaction.on_commit(lambda: _start_cleanup([name]))

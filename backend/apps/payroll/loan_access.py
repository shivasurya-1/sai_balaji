"""Who may open Loans & Advances: Admin only (owner decision, 15 Dec 2026).

Management agrees a loan in person and Admin keeps the record, so payroll rights alone (Head Office HR, branch HR) do not open
it. An employee still sees their own recorded loan through the my-loans endpoints, which do not use this check."""
from core.permissions import has_perm

ADMIN_PERMISSION = 'settings.edit'
LOANS_ADMIN_ONLY = 'Only Admin can open loans and advances.'


def is_loan_admin(user, permission: str = 'payroll.view') -> bool:
    """An Admin who also holds the payroll right this action needs."""
    return has_perm(user, ADMIN_PERMISSION) and has_perm(user, permission)

"""GET /employees/headcount/ — the one headcount summary (see apps.accounts.services_headcount for the bucket definitions)."""
from __future__ import annotations

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.services_headcount import get_headcount
from core.access import SCOPE_DEFAULT, branch_scope_q, can_manage_team, data_scope, sees_all_branches
from core.permissions import has_perm as _has_perm
from core.responses import error, success


class EmployeeHeadcountView(APIView):
    """Query params: `branch` (name, optional), `as_of` (YYYY-MM-DD, optional). Scoped like the Employees directory."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not _has_perm(request.user, 'employees.view'):
            return error('You do not have permission to perform this action.', http_status=status.HTTP_403_FORBIDDEN)

        people = User.objects.exclude(employee_id='')
        # settings.edit first, same precedence fix as EmployeeListCreateView.get() —
        # a full admin who also holds a can_manage_team position must still see
        # everyone, not just their own direct reports.
        if sees_all_branches(request.user):
            pass
        elif can_manage_team(request.user) and data_scope(request.user) == SCOPE_DEFAULT:
            people = people.filter(reporting_manager=request.user)
        elif request.user.branch:
            people = people.filter(branch_scope_q(request.user, 'branch'))

        as_of = None
        as_of_raw = request.query_params.get('as_of', '').strip()
        if as_of_raw:
            from datetime import date
            try:
                as_of = date.fromisoformat(as_of_raw)
            except ValueError:
                return error('as_of must be in YYYY-MM-DD format.', data={'as_of': 'as_of must be in YYYY-MM-DD format.'})

        branch = request.query_params.get('branch', '').strip()
        return success('Headcount retrieved.', data=get_headcount(
            branch=None if branch in ('', 'all') else branch, as_of=as_of, base_queryset=people,
        ))

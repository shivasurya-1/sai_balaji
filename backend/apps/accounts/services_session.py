"""
What a signed-in session looks like: the user payload the frontend stores, and the two httpOnly token cookies.

One place for it, used by the password login, token refresh, logout, and the candidate's one-time onboarding link, so every
path agrees on cookie names (`sbhrms_*`, with legacy `royal_*` fallback on read) and attributes (`HttpOnly`, `SameSite=Lax`,
`Secure` outside DEBUG).
"""
from __future__ import annotations

from django.conf import settings

from core.access import can_manage_branch, can_manage_team
from core.permissions import effective_permission_codenames

ACCESS_COOKIE_NAME = 'sbhrms_access_token'
REFRESH_COOKIE_NAME = 'sbhrms_refresh_token'
LEGACY_ACCESS_COOKIE_NAME = 'royal_access_token'
LEGACY_REFRESH_COOKIE_NAME = 'royal_refresh_token'

ACCESS_COOKIE_MAX_AGE = 900          # 15 minutes
REFRESH_COOKIE_MAX_AGE = 604800      # 7 days


def get_access_cookie(request) -> str | None:
    """Read the access JWT cookie, preferring `sbhrms_access_token` with legacy fallback."""
    return request.COOKIES.get(ACCESS_COOKIE_NAME) or request.COOKIES.get(LEGACY_ACCESS_COOKIE_NAME)


def get_refresh_cookie(request) -> str | None:
    """Read the refresh JWT cookie, preferring `sbhrms_refresh_token` with legacy fallback."""
    return request.COOKIES.get(REFRESH_COOKIE_NAME) or request.COOKIES.get(LEGACY_REFRESH_COOKIE_NAME)


def access_summary(user) -> dict:
    """What a person may do, in the shape the frontend's navigation and search use. The login payload carries it too."""
    permissions = effective_permission_codenames(user)
    return {
        'permissions':     permissions,
        'can_manage_team': can_manage_team(user),
        'can_manage_branch': can_manage_branch(user),
        'is_superuser':    user.is_superuser or 'settings.edit' in permissions,
    }


def login_user_payload(user) -> dict:
    """The `user` object a successful login (or link exchange) returns."""
    from apps.accounts.views.shared import _login_assessment_status

    access = access_summary(user)
    return {
        'id':                  str(user.id),
        'email':               user.email,
        'full_name':           user.full_name,
        'employee_id':         user.employee_id,
        'department':          user.department,
        'designation':         user.designation,
        'branch':              user.branch,
        'must_change_password': user.must_change_password,
        'onboarding_status':   user.onboarding_status,
        'requires_self_service_onboarding': user.requires_self_service_onboarding,
        'assessment_status':   _login_assessment_status(user),
        **access,
    }


def set_access_cookie(response, access_token: str) -> None:
    secure = not settings.DEBUG
    response.set_cookie(
        ACCESS_COOKIE_NAME, access_token, max_age=ACCESS_COOKIE_MAX_AGE,
        httponly=True, secure=secure, samesite='Lax', path='/', domain=None,
    )
    response.delete_cookie(LEGACY_ACCESS_COOKIE_NAME, path='/', samesite='Lax')


def set_refresh_cookie(response, refresh_token: str) -> None:
    secure = not settings.DEBUG
    response.set_cookie(
        REFRESH_COOKIE_NAME, refresh_token, max_age=REFRESH_COOKIE_MAX_AGE,
        httponly=True, secure=secure, samesite='Lax', path='/', domain=None,
    )
    response.delete_cookie(LEGACY_REFRESH_COOKIE_NAME, path='/', samesite='Lax')


def set_auth_cookies(response, refresh) -> None:
    set_access_cookie(response, str(refresh.access_token))
    set_refresh_cookie(response, str(refresh))


def clear_auth_cookies(response) -> None:
    for name in (ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME, LEGACY_ACCESS_COOKIE_NAME, LEGACY_REFRESH_COOKIE_NAME):
        response.delete_cookie(name, path='/', samesite='Lax')

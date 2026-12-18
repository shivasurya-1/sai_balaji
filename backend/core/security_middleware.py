"""
Defense-in-depth API security wall:
1. Strict security response headers on every response (dev and prod).
2. `Cache-Control: no-store, private` on `/api/` responses so sensitive HR/payroll/PII payloads are never cached.
3. Cross-site Origin & Sec-Fetch-Site verification on state-changing cookie-authenticated `/api/` requests (CSRF defense).
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from django.conf import settings
from django.http import JsonResponse

_MUTATING_METHODS = frozenset({'POST', 'PUT', 'PATCH', 'DELETE'})
_AUTH_COOKIE_NAMES = (
    'sbhrms_access_token',
    'sbhrms_refresh_token',
    'royal_access_token',
    'royal_refresh_token',
)
_PERMISSIONS_POLICY = 'camera=(self), microphone=(self), geolocation=(self), payment=(), usb=()'


def _origin_is_trusted(origin: str, request) -> bool:
    origin = origin.rstrip('/')
    if not origin:
        return True

    # Same-origin match against request host (handles both http and https behind reverse proxy).
    parsed = urlparse(origin)
    if parsed.scheme in ('http', 'https') and parsed.netloc:
        request_host = request.get_host()
        if parsed.netloc.lower() == request_host.lower():
            return True

    allowed = {
        item.rstrip('/').lower()
        for item in (
            list(getattr(settings, 'CORS_ALLOWED_ORIGINS', []) or [])
            + list(getattr(settings, 'CSRF_TRUSTED_ORIGINS', []) or [])
        )
        if item
    }
    if origin.lower() in allowed:
        return True

    for pattern in getattr(settings, 'CORS_ALLOWED_ORIGIN_REGEXES', []) or []:
        if re.match(pattern, origin):
            return True
    return False


def _has_auth_cookie(request) -> bool:
    return any(request.COOKIES.get(name) for name in _AUTH_COOKIE_NAMES)


class ApiSecurityHeadersAndOriginMiddleware:
    """Enforces origin validation on mutating cookie-authenticated API calls and attaches strict security headers."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith('/api/') and request.method in _MUTATING_METHODS and _has_auth_cookie(request):
            fetch_site = (request.META.get('HTTP_SEC_FETCH_SITE') or '').strip().lower()
            origin = (request.META.get('HTTP_ORIGIN') or '').strip()
            if fetch_site == 'cross-site' or (origin and not _origin_is_trusted(origin, request)):
                return JsonResponse(
                    {'status': 'error', 'message': 'Cross-site request blocked for security reasons.', 'data': {}},
                    status=403,
                )

        response = self.get_response(request)
        self._apply_headers(request, response)
        return response

    @staticmethod
    def _apply_headers(request, response) -> None:
        response.setdefault('X-Content-Type-Options', 'nosniff')
        response.setdefault('X-Frame-Options', 'DENY')
        response.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        response.setdefault('Permissions-Policy', _PERMISSIONS_POLICY)
        response.setdefault('Cross-Origin-Opener-Policy', 'same-origin')

        if request.path.startswith('/api/') and 'Cache-Control' not in response:
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'

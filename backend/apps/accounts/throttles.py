from rest_framework.throttling import AnonRateThrottle, SimpleRateThrottle, UserRateThrottle


class LoginRateThrottle(AnonRateThrottle):
    scope = 'login'


class ExternalAPIKeyThrottle(SimpleRateThrottle):
    """
    Keyed by the caller's own API key (request.auth, set by
    ExternalAPIKeyAuthentication), not by IP — an AnonRateThrottle would
    lump every external system in together under whatever anon bucket
    their shared IP happens to hit, and would also mix them in with real
    anonymous traffic (forgot-password attempts, etc.) hitting from the
    same address.
    """
    scope = 'external_api'

    def get_cache_key(self, request, view):
        api_key = getattr(request, 'auth', None)
        if api_key is None:
            return None  # unauthenticated request — let authentication itself reject it
        return self.cache_format % {'scope': self.scope, 'ident': str(api_key.pk)}


class ForgotPasswordRateThrottle(AnonRateThrottle):
    scope = 'forgot_password'


class ResetPasswordRateThrottle(AnonRateThrottle):
    scope = 'reset_password'


class OTPVerifyRateThrottle(AnonRateThrottle):
    scope = 'otp_verify'


class ResendInviteRateThrottle(UserRateThrottle):
    """Keyed by the admin resending, not IP — ResendInviteView is
    authenticated, so AnonRateThrottle (IP-keyed) would be the wrong base:
    it would let one admin's resends count against every other admin
    sharing an office network, and barely limit a single admin at all."""
    scope = 'resend_invite'


class TokenRefreshRateThrottle(AnonRateThrottle):
    """Caps silent refreshes per person, and attempts with a missing or forged token per IP address.

    Everyone in an office shares one IP address and each signed-in person refreshes about every 11 minutes, so counting by
    address alone would block a whole office of some 30 people."""
    scope = 'token_refresh'

    def get_cache_key(self, request, view):
        from rest_framework_simplejwt.exceptions import TokenBackendError
        from rest_framework_simplejwt.settings import api_settings
        from rest_framework_simplejwt.state import token_backend

        from apps.accounts.services_session import get_refresh_cookie

        token = get_refresh_cookie(request) or request.data.get('refresh')
        try:
            # Signature checked, so nobody can spend another person's allowance with a made-up token.
            user_id = token_backend.decode(token, verify=True).get(api_settings.USER_ID_CLAIM) if token else None
        except TokenBackendError:
            user_id = None
        ident = f'user-{user_id}' if user_id else self.get_ident(request)
        return self.cache_format % {'scope': self.scope, 'ident': ident}


class ExternalWebhookThrottle(ExternalAPIKeyThrottle):
    """Same per-key bucketing as ExternalAPIKeyThrottle, but its own (higher) rate and counter: one project change
    pushes once per affected employee, so a burst from a big project would otherwise eat the polling budget of the
    read-only employees API (shared 'external_api' scope) and get the rest of the burst answered with 429."""
    scope = 'external_webhook'

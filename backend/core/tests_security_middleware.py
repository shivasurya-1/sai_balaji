"""Tests for ApiSecurityHeadersAndOriginMiddleware and Sai Balaji HRMS session cookie security."""
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.factories import make_role, make_user
from apps.accounts.services_session import ACCESS_COOKIE_NAME, LEGACY_ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME


class SecurityWallTests(TestCase):
    def setUp(self):
        cache.clear()
        self.role = make_role('sec_wall_emp')
        self.user = make_user('secwall@test.com', role=self.role, password='StrongPassword123!')
        self.client = APIClient()
        login_resp = self.client.post(
            reverse('login'),
            {'email': 'secwall@test.com', 'password': 'StrongPassword123!'},
            format='json',
        )
        self.assertEqual(login_resp.status_code, 200)
        self.access = login_resp.cookies[ACCESS_COOKIE_NAME].value
        self.refresh = login_resp.cookies[REFRESH_COOKIE_NAME].value

    def test_api_responses_include_strict_security_and_no_cache_headers(self):
        resp = self.client.get('/api/company/public-branding/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(resp['X-Frame-Options'], 'DENY')
        self.assertEqual(resp['Referrer-Policy'], 'strict-origin-when-cross-origin')
        self.assertEqual(resp['Cross-Origin-Opener-Policy'], 'same-origin')
        self.assertIn('no-store', resp['Cache-Control'])
        self.assertIn('private', resp['Cache-Control'])

    def test_cross_site_origin_on_cookie_authenticated_post_is_blocked(self):
        self.client.cookies[ACCESS_COOKIE_NAME] = self.access
        resp = self.client.post(
            reverse('logout'), {}, format='json',
            HTTP_ORIGIN='https://evil-attacker.example',
        )
        self.assertEqual(resp.status_code, 403)
        self.assertIn('Cross-site request blocked', resp.json()['message'])

    def test_cross_site_sec_fetch_site_on_cookie_authenticated_post_is_blocked(self):
        self.client.cookies[ACCESS_COOKIE_NAME] = self.access
        resp = self.client.post(
            reverse('logout'), {}, format='json',
            HTTP_SEC_FETCH_SITE='cross-site',
        )
        self.assertEqual(resp.status_code, 403)

    def test_trusted_origin_on_cookie_authenticated_post_is_allowed(self):
        self.client.cookies[ACCESS_COOKIE_NAME] = self.access
        self.client.cookies[REFRESH_COOKIE_NAME] = self.refresh
        resp = self.client.post(
            reverse('logout'), {}, format='json',
            HTTP_ORIGIN='http://localhost:3000',
            HTTP_SEC_FETCH_SITE='same-site',
        )
        self.assertEqual(resp.status_code, 200)

    def test_legacy_royal_access_cookie_still_authenticates_seamlessly(self):
        legacy_client = APIClient()
        legacy_client.cookies[LEGACY_ACCESS_COOKIE_NAME] = self.access
        resp = legacy_client.get('/api/employees/me/')
        self.assertEqual(resp.status_code, 200)

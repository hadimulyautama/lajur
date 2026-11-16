"""In-process synthetic Django settings check; no DB, server or network."""
import unittest
from django.conf import settings
from django_runtime.hosted_settings_candidate_nov16 import candidate_security_settings


class HostedDjangoCandidateTest(unittest.TestCase):
    def test_explicit_security_settings_and_csrf_cookie(self):
        values = {'LAJUR_HOSTED_HOST': 'synthetic.example.test',
                  'LAJUR_HOSTED_ORIGIN': 'https://synthetic.example.test',
                  'LAJUR_HOSTED_DATABASE_HOST': 'ledger.railway.internal',
                  'LAJUR_HOSTED_DATABASE_PORT': '5432',
                  'LAJUR_HOSTED_DATABASE_NAME': 'fixture_db',
                  'LAJUR_HOSTED_DATABASE_USER': 'fixture_user',
                  'LAJUR_HOSTED_WORKER': 'off',
                  'LAJUR_HOSTED_SECRET_KEY': 'SYNTHETIC-KEY-' * 5,
                  'LAJUR_HOSTED_DATABASE_PASSWORD': 'SYNTHETIC-PASSWORD'}
        candidate = candidate_security_settings(values)
        self.assertEqual(candidate['ALLOWED_HOSTS'], ['synthetic.example.test'])
        self.assertEqual(candidate['CSRF_TRUSTED_ORIGINS'], ['https://synthetic.example.test'])
        self.assertTrue(candidate['SESSION_COOKIE_SECURE'])
        self.assertTrue(candidate['CSRF_COOKIE_SECURE'])
        self.assertTrue(candidate['SESSION_COOKIE_HTTPONLY'])
        self.assertEqual(candidate['SESSION_COOKIE_SAMESITE'], 'Strict')
        self.assertFalse(candidate['LAJUR_LOCAL_JOBS_ENABLED'])
        self.assertIsNone(candidate['SECURE_PROXY_SSL_HEADER'])
        self.assertFalse(candidate['USE_X_FORWARDED_HOST'])
        self.assertTrue(candidate['SECURE_SSL_REDIRECT'])
        if not settings.configured:
            settings.configure(**candidate, DEFAULT_CHARSET='utf-8')
        from django.http import HttpResponse
        from django.middleware.csrf import CsrfViewMiddleware, get_token
        from django.test import RequestFactory
        request = RequestFactory().get('/', HTTP_HOST='synthetic.example.test', secure=True)
        self.assertEqual(request.get_host(), 'synthetic.example.test')
        self.assertTrue(request.is_secure())
        get_token(request)
        response = CsrfViewMiddleware(lambda req: HttpResponse('fixture'))(request)
        self.assertTrue(response.cookies['csrftoken']['secure'])
        self.assertEqual(response.cookies['csrftoken']['samesite'], 'Strict')

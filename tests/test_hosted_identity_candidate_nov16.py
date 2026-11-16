"""Synthetic in-process identity config; no actual database or network."""
import unittest
from django.conf import settings
from django_runtime.hosted_settings_candidate_nov16 import candidate_identity_settings


class HostedIdentityCandidateTest(unittest.TestCase):
    def test_private_identity_and_missing_input(self):
        data = {'LAJUR_HOSTED_HOST': 'synthetic.example.test',
                'LAJUR_HOSTED_ORIGIN': 'https://synthetic.example.test',
                'LAJUR_HOSTED_DATABASE_HOST': 'identity.railway.internal',
                'LAJUR_HOSTED_DATABASE_PORT': '5432',
                'LAJUR_HOSTED_DATABASE_NAME': 'identity_fixture',
                'LAJUR_HOSTED_DATABASE_USER': 'identity_user',
                'LAJUR_HOSTED_WORKER': 'off',
                'LAJUR_HOSTED_SECRET_KEY': 'SYNTHETIC-KEY-' * 5,
                'LAJUR_HOSTED_DATABASE_PASSWORD': 'SYNTHETIC-PASSWORD'}
        result = candidate_identity_settings(data)
        self.assertEqual(result['ALLOWED_HOSTS'], ['synthetic.example.test'])
        self.assertEqual(result['CSRF_TRUSTED_ORIGINS'], ['https://synthetic.example.test'])
        self.assertTrue(result['SESSION_COOKIE_SECURE'])
        self.assertTrue(result['CSRF_COOKIE_SECURE'])
        self.assertIsNone(result['SECURE_PROXY_SSL_HEADER'])
        self.assertFalse(result['LAJUR_LOCAL_JOBS_ENABLED'])
        db = result['DATABASES']['default']
        self.assertEqual((db['ENGINE'], db['HOST'], db['PORT'], db['NAME'], db['USER']),
                         ('django.db.backends.postgresql', 'identity.railway.internal', 5432,
                          'identity_fixture', 'identity_user'))
        self.assertEqual(db['PASSWORD'], data['LAJUR_HOSTED_DATABASE_PASSWORD'])
        self.assertEqual(db['CONN_MAX_AGE'], 0)
        if not settings.configured:
            settings.configure(**result, DEFAULT_CHARSET='utf-8')
        from django.db import connections
        configured = connections['default'].settings_dict
        self.assertEqual(configured['HOST'], 'identity.railway.internal')
        self.assertEqual(configured['NAME'], 'identity_fixture')
        self.assertEqual(configured['ENGINE'], 'django.db.backends.postgresql')
        self.assertIsNone(connections['default'].connection)
        class Observe(dict):
            secret_accessed = False
            def get(self, key, default=None):
                if key in ('LAJUR_HOSTED_SECRET_KEY', 'LAJUR_HOSTED_DATABASE_PASSWORD'):
                    self.secret_accessed = True
                return super().get(key, default)
        incomplete = Observe(data, LAJUR_HOSTED_DATABASE_HOST='')
        with self.assertRaisesRegex(ValueError, '^Private database host configuration invalid$'):
            candidate_identity_settings(incomplete)
        self.assertFalse(incomplete.secret_accessed)
        self.assertIsNone(connections['default'].connection)

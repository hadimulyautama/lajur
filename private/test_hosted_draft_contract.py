"""Offline route and v1 registry wiring; not a PostgreSQL/HTTP acceptance test."""
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from django.conf import settings

settings.configure(HOST='lajur.example.test',ALLOWED_HOSTS=['lajur.example.test'],SECRET_KEY='fixture-only',INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django_runtime.apps.RuntimeConfig'],AUTH_USER_MODEL='django_runtime.User',DATABASES={'default':{'ENGINE':'django.db.backends.dummy'}})
import django
django.setup()
from django.urls import Resolver404,resolve
from hosted_profile import readiness
from verified_standalone import ServerRegistry

class Tests(unittest.TestCase):
    def test_v1_runs_identity_and_tenant_fences(self):
        binding=SimpleNamespace(actor='a',company='c',role='r',secret=lambda:'fixture')
        registry=ServerRegistry(target=object(),target_id='fixture',generation=1,identity_role='identity',bindings=(binding,),storage_root=Path('/tmp'),public_host='fixture.invalid',expires_at=1,config_sha256='0'*64)
        conn=Mock();conn.transaction.return_value=nullcontext();role=SimpleNamespace(open_connection=lambda:conn)
        with patch('hosted_profile.registry.current_registry',return_value=registry),patch('verified_standalone._validate') as validate,patch('hosted_profile.identity_target.verify_identity_registry') as identity,patch('standalone_target_registry.server_role',return_value=role),patch.object(readiness.draft_store,'_fence') as fence,patch.object(readiness.draft_store,'_check_account_scope') as accounts:
            self.assertTrue(readiness.draft_ready())
            validate.assert_called_once_with(registry);identity.assert_called_once_with(registry);fence.assert_called_once();accounts.assert_called_once_with(conn,'c');conn.close.assert_called_once()
    def test_unknown_registry_cannot_skip_reader_or_validation(self):
        registry=SimpleNamespace(bindings=(object(),),reader_bindings=())
        with patch('hosted_profile.registry.current_registry',return_value=registry),patch('hosted_profile.identity_target.verify_identity_registry') as identity:
            self.assertFalse(readiness.draft_ready());identity.assert_not_called()
    def test_origin_guard_denies_cross_site_form(self):
        from django.test import RequestFactory
        from django.http import HttpResponse
        from hosted_profile.security import CanonicalOrigin
        handler=CanonicalOrigin(lambda request:HttpResponse('ok'))
        factory=RequestFactory()
        bad=factory.post('/manual-drafts',HTTP_HOST='lajur.example.test',HTTP_ORIGIN='https://other.example.test')
        good=factory.post('/manual-drafts',HTTP_HOST='lajur.example.test',HTTP_ORIGIN='https://lajur.example.test')
        self.assertEqual(handler(bad).status_code,403)
        self.assertEqual(handler(good).status_code,200)
    def test_default_urlconf_is_also_draft_only(self):
        from hosted_profile import urls
        with self.assertRaises(Resolver404):resolve('/reports/trial',urlconf=tuple(urls.urlpatterns))
        with self.assertRaises(Resolver404):resolve('/journal/post',urlconf=tuple(urls.urlpatterns))
    def test_unsupported_routes_do_not_resolve(self):
        import draft_only_urls
        for path in ('/reports/trial','/journal','/journal/post','/manual-drafts/post'):
            with self.subTest(path=path),self.assertRaises(Resolver404):resolve(path,urlconf=tuple(draft_only_urls.urlpatterns))
        self.assertTrue(resolve('/login',urlconf=tuple(draft_only_urls.urlpatterns)))
        self.assertTrue(resolve('/manual-drafts',urlconf=tuple(draft_only_urls.urlpatterns)))
if __name__=='__main__':unittest.main()

"""Offline control-flow tests. This is not a PostgreSQL readiness proof."""
from contextlib import nullcontext
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
root=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(root),str(root/'qa/runtime_overlay'),str(root/'runtime')]
import django_runtime
django_runtime.__path__.insert(0,str(root/'qa/runtime_overlay/django_runtime'))
from django.conf import settings
settings.configure(HOST='lajur.example.test',ALLOWED_HOSTS=['lajur.example.test'],SECRET_KEY='synthetic-test-key',INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django_runtime.apps.RuntimeConfig'],AUTH_USER_MODEL='django_runtime.User',DATABASES={'default':{'ENGINE':'django.db.backends.dummy'}})
import django
django.setup()
from hosted_profile import readiness

class ReadinessTests(unittest.TestCase):
    def test_all_bindings_require_identity_fence_and_accounts(self):
        binding=SimpleNamespace(actor='a',company='c',role='r',secret=lambda:'fixture')
        registry=SimpleNamespace(bindings=(binding,),reader_bindings=(),target=object())
        conn=Mock();conn.transaction.return_value=nullcontext()
        role=SimpleNamespace(open_connection=lambda:conn)
        with patch('hosted_profile.registry.current_registry',return_value=registry), patch('hosted_profile.identity_target.verify_identity_registry') as identity, patch('standalone_target_registry.server_role',return_value=role), patch.object(readiness.draft_store,'_fence') as fence, patch.object(readiness.draft_store,'_check_account_scope') as accounts:
            self.assertTrue(readiness.draft_ready())
            identity.assert_called_once_with(registry);fence.assert_called_once();accounts.assert_called_once_with(conn,'c');conn.close.assert_called_once()
    def test_health_host_is_limited_to_nonsecret_get_ready(self):
        from django.test import RequestFactory
        from hosted_profile.security import CanonicalOrigin
        from hosted_profile.urls import urlpatterns
        self.assertEqual([str(p.pattern) for p in urlpatterns].count('ready'),1)
        factory=RequestFactory()
        with patch.object(readiness,'draft_ready',return_value=False):
            response=CanonicalOrigin(readiness.ready)(factory.get('/ready',HTTP_HOST='lajur.example.test'))
            self.assertEqual((response.status_code,response.content),(503,b'not ready'))
            health=CanonicalOrigin(readiness.ready)(factory.get('/ready',HTTP_HOST='healthcheck.railway.app'))
            self.assertEqual((health.status_code,health.content),(503,b'not ready'))
            for method,path,host in [('get','/login','healthcheck.railway.app'),('post','/ready','healthcheck.railway.app'),('get','/ready','healthcheck.railway.app.evil.test'),('get','/ready/','healthcheck.railway.app')]:
                request=getattr(factory,method)(path,HTTP_HOST=host)
                if host.endswith('.evil.test'):
                    from django.core.exceptions import DisallowedHost
                    with self.assertRaises(DisallowedHost): CanonicalOrigin(readiness.ready)(request)
                else:
                    self.assertEqual(CanonicalOrigin(readiness.ready)(request).status_code,403)
        with patch.object(readiness,'draft_ready',return_value=True):
            health=CanonicalOrigin(readiness.ready)(factory.get('/ready',HTTP_HOST='healthcheck.railway.app'))
            self.assertEqual((health.status_code,health.content),(200,b'ready'))

    def test_fail_closed_when_proof_or_catalog_missing(self):
        binding=SimpleNamespace(actor='a',company='c',role='r',secret=lambda:'fixture')
        registry=SimpleNamespace(bindings=(binding,),reader_bindings=(),target=object())
        conn=Mock();conn.transaction.return_value=nullcontext()
        with patch('hosted_profile.registry.current_registry',side_effect=RuntimeError): self.assertFalse(readiness.draft_ready())
        with patch('hosted_profile.registry.current_registry',return_value=registry), patch('hosted_profile.identity_target.verify_identity_registry'),patch('standalone_target_registry.server_role',return_value=SimpleNamespace(open_connection=lambda:conn)),patch.object(readiness.draft_store,'_fence',side_effect=ValueError):
            self.assertFalse(readiness.draft_ready());conn.close.assert_called_once()
        with patch('hosted_profile.registry.current_registry',return_value=SimpleNamespace(bindings=())): self.assertFalse(readiness.draft_ready())
        with patch('hosted_profile.registry.current_registry',return_value=SimpleNamespace(bindings=(None,)*9,reader_bindings=())): self.assertFalse(readiness.draft_ready())

class NavigationTests(unittest.TestCase):
    def test_preserves_original_menu_and_only_links_enabled_slices(self):
        import ast
        import re
        from hosted_profile import navigation
        source=(root/'runtime/lajur/views.py') if (root/'runtime/lajur/views.py').is_file() else (root/'lajur/views.py')
        product=ast.parse(source.read_text())
        layout=next(node for node in product.body if isinstance(node,ast.FunctionDef) and node.name=='layout')
        assignment=next(node for node in layout.body if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='nav' for target in node.targets))
        source=ast.literal_eval(assignment.value)
        self.assertEqual(navigation.PRODUCT_MENU,tuple((item[0],item[1]) for item in source if item[0] not in ('/','/companies')))
        for base_role, access, expected in [('owner',(True,True),{'/','/companies','/manual-drafts'}),('accountant',(True,True),{'/','/companies','/manual-drafts'}),('viewer',(True,False),{'/','/companies'})]:
            with self.subTest(role=base_role), patch.object(navigation,'draft_access',return_value=access):
                html=str(navigation.menu(SimpleNamespace(role=SimpleNamespace(base_role=base_role))))
                self.assertEqual(set(re.findall(r'href="([^"]+)"',html)),expected)
                self.assertIn('<details>',html);self.assertIn('<summary>',html)
                self.assertIn('Laporan — belum aktif',html)
                self.assertNotIn('<form',html)
    def test_report_menu_requires_matching_reader_and_admin(self):
        from hosted_profile import navigation
        import re
        member=SimpleNamespace(user_id='actor-a',company_id='company-a')
        match=SimpleNamespace(actor='actor-a',company='company-a')
        other=SimpleNamespace(actor='actor-a',company='company-b')
        for permission,readers,expected in [((True,True),(match,),True),((True,True),(other,),False),((True,True),(),False),((True,False),(match,),False)]:
            with self.subTest(permission=permission,readers=len(readers)),patch.object(navigation,'draft_access',return_value=permission),patch('hosted_profile.registry.current_registry',return_value=SimpleNamespace(reader_bindings=readers)):
                links=re.findall(r'href="([^"]+)"',str(navigation.menu(member)))
                self.assertEqual('/reports/trial' in links,expected)

    def test_report_markup_for_small_viewport_is_keyboard_reachable(self):
        from django.test import RequestFactory
        from hosted_profile import report_views
        request=RequestFactory().get('/reports/trial',{'start':'2026-01-01','end':'2026-01-31'})
        request.user=SimpleNamespace(is_authenticated=True)
        row={'code':'101','name':'Kas Contoh','opening':0,'debit':125000,'credit':0,'closing':125000}
        with patch.object(report_views,'read_for_session',return_value=[row]):
            html=report_views.trial(request).content.decode()
        self.assertIn('name="viewport"',html)
        self.assertIn('tabindex="0"',html)
        self.assertIn('aria-label="Tabel Neraca Saldo"',html)
        self.assertIn('Draf tidak termasuk',html)

    def test_original_pages_are_not_connected_without_native_guard(self):
        from django.urls import Resolver404,resolve
        from hosted_profile.urls import urlpatterns
        with self.assertRaises(Resolver404): resolve('/reports',urlconf=tuple(urlpatterns))
        from hosted_profile.views import page
        from django.utils.html import format_html
        rendered=page(format_html('<p>{}</p>','Data contoh'))
        self.assertIn(b'name="viewport"',rendered.content)

if __name__=='__main__':unittest.main()

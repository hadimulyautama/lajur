"""Offline staff runtime packaging checks, with synthetic inputs only."""
import os,subprocess,sys,tempfile,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PYTHONPATH=os.pathsep.join((str(ROOT/'runtime'),str(ROOT),'/install/lib/python3.11/site-packages'))
class Tests(unittest.TestCase):
    def run_python(self,code,env):
        return subprocess.run([sys.executable,'-B','-c',code],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=20)
    def env(self,ca):
        return {'PATH':'/usr/local/bin:/usr/bin:/bin','PYTHONPATH':PYTHONPATH,
          'LAJUR_HOSTED_HOST':'lajur.example.test','LAJUR_HOSTED_DJANGO_SECRET':'x'*64,
          'LAJUR_HOSTED_IDENTITY_HOST':'fixture-db.railway.internal','LAJUR_HOSTED_IDENTITY_DB':'lajur_pilot_qa',
          'LAJUR_HOSTED_IDENTITY_USER':'lajur_identity_web','LAJUR_HOSTED_IDENTITY_PASSWORD':'fixture-only',
          'LAJUR_HOSTED_IDENTITY_CA':str(ca)}
    def test_missing_release_pins_do_not_start(self):
        env={'PATH':'/usr/local/bin:/usr/bin:/bin','PYTHONPATH':PYTHONPATH,'PORT':'8000'}
        proc=subprocess.run([sys.executable,'-B',str(ROOT/'staff_draft_start.py')],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
        self.assertNotEqual(proc.returncode,0);self.assertIn(b'draft startup held',proc.stderr)
    def test_hosted_settings_restrict_host_role_and_tls(self):
        with tempfile.TemporaryDirectory() as temp:
            ca=Path(temp)/'ca.pem';ca.write_text('fixture-placeholder')
            env=self.env(ca)
            code="from hosted_profile import settings as s; d=s.DATABASES['default']; assert s.ALLOWED_HOSTS==['lajur.example.test'] and s.CSRF_TRUSTED_ORIGINS==['https://lajur.example.test'] and s.SESSION_COOKIE_SECURE and s.SESSION_COOKIE_HTTPONLY and s.CSRF_COOKIE_SECURE and s.CSRF_COOKIE_HTTPONLY and d['OPTIONS']['sslmode']=='verify-full' and d['USER']=='lajur_identity_web' and d['HOST']=='fixture-db.railway.internal'"
            self.assertEqual(self.run_python(code,env).returncode,0)
            for key,value in [('LAJUR_HOSTED_IDENTITY_USER','postgres'),('LAJUR_HOSTED_IDENTITY_HOST','outside.example.test'),('LAJUR_HOSTED_HOST','')]:
                proc=self.run_python('import hosted_profile.settings',{**env,key:value});self.assertNotEqual(proc.returncode,0,key)
    def test_readiness_and_sidebar_scope_are_explicit(self):
        code="""from django.conf import settings
settings.configure(HOST='lajur.example.test',ALLOWED_HOSTS=['lajur.example.test','healthcheck.railway.app'],SECRET_KEY='fixture',INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django_runtime.apps.RuntimeConfig'],AUTH_USER_MODEL='django_runtime.User',DATABASES={'default':{'ENGINE':'django.db.backends.dummy'}})
import django;django.setup()
from django.test import RequestFactory
from django.http import HttpResponse
from unittest.mock import patch
from hosted_profile import readiness
from hosted_profile.security import CanonicalOrigin
from django.urls import resolve,Resolver404
import draft_only_urls
rf=RequestFactory()
with patch.object(readiness,'draft_ready',return_value=False):
 assert readiness.ready(rf.get('/ready')).status_code==503
with patch.object(readiness,'draft_ready',return_value=True):
 assert readiness.ready(rf.get('/ready')).status_code==200
handler=CanonicalOrigin(lambda request:HttpResponse('ok'))
assert handler(rf.get('/login',HTTP_HOST='healthcheck.railway.app')).status_code==403
assert handler(rf.get('/ready',HTTP_HOST='healthcheck.railway.app')).status_code==200
for path in ('/reports/trial','/journal/post'):
 try:resolve(path,urlconf=tuple(draft_only_urls.urlpatterns))
 except Resolver404:pass
 else:raise AssertionError('unsupported route open')
from hosted_profile.navigation import PRODUCT_MENU
assert any(name=='Penjualan' for _,name in PRODUCT_MENU) and any(name=='Laporan' for _,name in PRODUCT_MENU)
"""
        env={'PATH':'/usr/local/bin:/usr/bin:/bin','PYTHONPATH':PYTHONPATH}
        proc=self.run_python(code,env);self.assertEqual(proc.returncode,0,proc.stderr)
if __name__=='__main__':unittest.main()

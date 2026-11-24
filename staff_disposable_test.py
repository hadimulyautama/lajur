"""Offline synthetic tests; not a hosted or PostgreSQL acceptance test."""
import base64,hashlib,json,os,stat,subprocess,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import staff_disposable_anchor as anchor
from hosted_profile import disposable_ca,disposable_receipt,disposable_registry

PINS=dict(TARGET_ID='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',PROJECT='fixture-project',ENVIRONMENT='fixture-env',SERVICE='fixture-service',DEPLOYMENT='fixture-deploy',VOLUME_NAME='fixture-volume',VOLUME_ID='fixture-volume-id',IMAGE_SHA256='a'*64,SYSTEM_IDENTIFIER='123456789')
DOC=dict(version=1,purpose='lajur-disposable-live-v1',target_id=PINS['TARGET_ID'],project=PINS['PROJECT'],environment=PINS['ENVIRONMENT'],service=PINS['SERVICE'],deployment=PINS['DEPLOYMENT'],volume_name=PINS['VOLUME_NAME'],volume_id=PINS['VOLUME_ID'],image_sha256=PINS['IMAGE_SHA256'],system_identifier=PINS['SYSTEM_IDENTIFIER'],mount='/var/lib/postgresql',public_domains=0,tcp_proxies=0,issued_at=1000,expires_at=1200)
def encoded(doc):return json.dumps(doc,sort_keys=True,separators=(',',':')).encode()
class Tests(unittest.TestCase):
    def test_ca_pinned_materializes_before_settings_and_wrong_ca_denied(self):
        with tempfile.TemporaryDirectory(prefix='lajur-ca-test-') as temp:
            key=Path(temp)/'key';cert=Path(temp)/'cert'
            subprocess.run(['/usr/bin/openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),'-out',str(cert),'-subj','/CN=fixture','-days','1'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
            raw=cert.read_bytes();values={'LAJUR_DATABASE_CA_B64':base64.b64encode(raw).decode()};pin=hashlib.sha256(raw).hexdigest()
            with self.assertRaises(ValueError):disposable_ca.prepare(values,'0'*64)
            mixed=raw+b'-----BEGIN PRIVATE KEY-----\nAA==\n-----END PRIVATE KEY-----\n'
            with self.assertRaises(ValueError):disposable_ca.prepare({'LAJUR_DATABASE_CA_B64':base64.b64encode(mixed).decode()},hashlib.sha256(mixed).hexdigest())
            root,path=disposable_ca.prepare(values,pin)
            try:
                self.assertTrue(path.is_absolute());self.assertEqual(path.read_bytes(),raw)
                self.assertEqual(stat.S_IMODE(root.stat().st_mode),0o700);self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o400)
            finally:
                path.unlink();root.rmdir()
    def test_receipt_default_denies_and_wrong_targets_denied(self):
        raw=encoded(DOC);v=base64.b64encode(raw).decode();reg=SimpleNamespace(target_id=PINS['TARGET_ID'])
        with self.assertRaises(ValueError):disposable_receipt.verify(v,reg,1100)
        with patch.multiple(anchor,**PINS,RECEIPT_SHA256=hashlib.sha256(raw).hexdigest()):
            self.assertTrue(disposable_receipt.verify(v,reg,1100))
            with self.assertRaises(ValueError):disposable_receipt.verify(v,reg,1200)
            with self.assertRaises(ValueError):disposable_receipt.verify(v,SimpleNamespace(target_id='wrong'),1100)
            for key,value in [('service','wrong'),('volume_id','wrong'),('image_sha256','b'*64),('public_domains',1),('tcp_proxies',1),('system_identifier','99')]:
                altered=encoded({**DOC,key:value});av=base64.b64encode(altered).decode()
                with self.subTest(key=key),patch.object(anchor,'RECEIPT_SHA256',hashlib.sha256(altered).hexdigest()),self.assertRaises(ValueError):disposable_receipt.verify(av,reg,1100)
    def test_disposable_registry_does_not_request_backup_receipt(self):
        target=SimpleNamespace(ca_sha256='a'*64);reg=SimpleNamespace(target=target)
        with patch.object(disposable_registry,'_registry',None),patch.object(anchor,'CA_SHA256','a'*64),patch('manual_pilot_trusted_source.load_server_registry',return_value=reg),patch('standalone_target_registry._validate'),patch('verified_standalone._validate'),patch('hosted_profile.disposable_registry.verify',return_value=True),patch('hosted_profile.disposable_marker.verify'),patch('pilot_registry_installation.verify_operational_proofs',side_effect=AssertionError('backup verifier used')):
            self.assertIs(disposable_registry.current_registry(),reg)
    def test_registry_rejects_wrong_ca_before_database_marker(self):
        target=SimpleNamespace(ca_sha256='b'*64);reg=SimpleNamespace(target=target)
        with patch.object(disposable_registry,'_registry',None),patch.object(anchor,'CA_SHA256','a'*64),patch('manual_pilot_trusted_source.load_server_registry',return_value=reg),patch('standalone_target_registry._validate'),patch('verified_standalone._validate'),patch('hosted_profile.disposable_registry.verify',return_value=True),patch('hosted_profile.disposable_marker.verify') as marker:
            with self.assertRaises(RuntimeError):disposable_registry.current_registry()
            marker.assert_not_called()
    def test_marker_requires_single_exact_database_marker(self):
        from hosted_profile import disposable_marker
        class Cursor:
            def __init__(self,rows):self.rows=rows
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def execute(self,query):self.query=query
            def fetchall(self):return self.rows
        registry=SimpleNamespace(target_id=PINS['TARGET_ID'],generation=1)
        row=(registry.target_id,1,'r',False,False,True,False,False,False,False,False,False)
        class Connections:
            def __init__(self,rows):self.rows=rows
            def __getitem__(self,key):return SimpleNamespace(cursor=lambda:Cursor(self.rows))
        with patch('hosted_profile.identity_target.verify_identity_registry'),patch('django.db.connections',Connections([row])):
            disposable_marker.verify(registry)
        for rows in ([],[('wrong',*row[1:])],[row,row]):
            with self.subTest(rows=rows),patch('hosted_profile.identity_target.verify_identity_registry'),patch('django.db.connections',Connections(rows)),self.assertRaises(ValueError):disposable_marker.verify(registry)
    def test_persistent_registry_still_demands_operational_proofs(self):
        from django.conf import settings
        if not settings.configured:settings.configure(LAJUR_DISPOSABLE_PROFILE=False)
        from hosted_profile import registry as persistent
        target=SimpleNamespace();reg=SimpleNamespace(target=target)
        with patch.object(persistent,'_registry',None),patch.object(settings,'LAJUR_DISPOSABLE_PROFILE',False),patch('manual_pilot_trusted_source.load_server_registry',return_value=reg),patch('standalone_target_registry._validate'),patch('verified_standalone._validate'),patch('pilot_registry_installation.verify_operational_proofs',return_value=False) as proof:
            with self.assertRaises(RuntimeError):persistent.current_registry()
            proof.assert_called_once_with(reg)
    def test_disposable_settings_keep_postgres_tls_and_draft_only(self):
        with tempfile.TemporaryDirectory(prefix='lajur-settings-test-') as temp:
            ca=Path(temp)/'ca.pem';ca.write_text('fixture-placeholder')
            root=Path(__file__).resolve().parent
            env={'PATH':'/usr/local/bin:/usr/bin:/bin','PYTHONPATH':os.pathsep.join((str(root/'runtime'),str(root),'/install/lib/python3.11/site-packages')),
              'LAJUR_HOSTED_HOST':'lajur.example.test','LAJUR_HOSTED_DJANGO_SECRET':'x'*64,
              'LAJUR_HOSTED_IDENTITY_HOST':'fixture-db.railway.internal','LAJUR_HOSTED_IDENTITY_DB':'lajur_pilot_qa',
              'LAJUR_HOSTED_IDENTITY_USER':'lajur_identity_web','LAJUR_HOSTED_IDENTITY_PASSWORD':'fixture-only','LAJUR_HOSTED_IDENTITY_CA':str(ca)}
            code="import disposable_settings as s; d=s.DATABASES['default']; assert s.LAJUR_DISPOSABLE_PROFILE is True and s.ROOT_URLCONF=='draft_only_urls' and d['ENGINE']=='django.db.backends.postgresql' and d['OPTIONS']['sslmode']=='verify-full' and s.SESSION_COOKIE_SECURE and s.CSRF_COOKIE_SECURE"
            result=subprocess.run([sys.executable,'-B','-c',code],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
            self.assertEqual(result.returncode,0)
    def test_preflight_secret_copy_is_removed_before_exec(self):
        import pilot_registry_installation as installation
        from railway_runtime_materializer import PrivateInputs
        import staff_disposable_start
        root=Path(tempfile.mkdtemp(prefix='lajur-runtime-',dir='/tmp'))
        state=PrivateInputs(root)
        for directory in (state.config,state.secrets,state.approval):directory.mkdir(mode=0o700)
        (state.secrets/'fixture').write_text('synthetic-only')
        with patch.object(installation,'_STATE',state):
            staff_disposable_start._release_preflight_inputs()
            self.assertIsNone(installation._STATE);self.assertFalse(root.exists())
    def test_preflight_secret_cleanup_failure_holds_startup(self):
        import pilot_registry_installation as installation
        import staff_disposable_start
        with tempfile.TemporaryDirectory(prefix='lajur-runtime-',dir='/tmp') as directory:
            state=SimpleNamespace(root=Path(directory),cleanup=lambda:None)
            with patch.object(installation,'_STATE',state),self.assertRaises(ValueError):staff_disposable_start._release_preflight_inputs()
    def test_unconfigured_entrypoint_exits_before_serving(self):
        root=Path(__file__).resolve().parent
        env={'PATH':'/usr/local/bin:/usr/bin:/bin','PORT':'8000','PYTHONPATH':os.pathsep.join((str(root/'runtime'),str(root),'/install/lib/python3.11/site-packages'))}
        result=subprocess.run([sys.executable,'-B',str(root/'staff_disposable_start.py')],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
        self.assertNotEqual(result.returncode,0);self.assertIn(b'disposable startup held',result.stderr)
    def test_empty_pins_and_nonposting_routes_remain_closed(self):
        import staff_disposable_start
        with self.assertRaises((TypeError,ValueError)):staff_disposable_start.preflight()
        with patch.object(anchor,'RECEIPT_SHA256',None),self.assertRaises(ValueError):disposable_receipt.verify('',SimpleNamespace(target_id='x'),1100)
if __name__=='__main__':unittest.main()

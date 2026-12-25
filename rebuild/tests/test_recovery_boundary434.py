"""ASGI boundary-only unit tests: no canonical host, session, claims or DB."""
import asyncio,importlib.util,os,pathlib,unittest
from unittest.mock import patch
P=pathlib.Path(__file__).resolve().parents[1]/'app/recovery_boundary434.py'
spec=importlib.util.spec_from_file_location('boundary434',P)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class BoundaryTests(unittest.IsolatedAsyncioTestCase):
 async def dispatch(self,method,path,raw=None,kind='http'):
  calls=[];sent=[];scope={'type':kind,'method':method,'path':path,'raw_path':raw if raw is not None else path.encode()}
  async def canonical(s,r,w):calls.append(s)
  async def receive():raise AssertionError('Blocked body must not be consumed')
  async def send(x):sent.append(x)
  await m.MutationBoundary(canonical)(scope,receive,send)
  return scope,calls,sent
 async def test_business_post_not_delegated(self):
  for p in ('/kontak/1','/produk/1/status','/api/supplier-money/v1/commands','/biaya/dokumen/baru'):
   with self.subTest(path=p):
    _,calls,sent=await self.dispatch('POST',p);self.assertEqual(calls,[]);self.assertEqual(sent[0]['status'],503)
 async def test_other_mutation_methods_denied(self):
  for method in ('PUT','PATCH','DELETE'):
   _,calls,sent=await self.dispatch(method,'/produk/1');self.assertFalse(calls);self.assertEqual(sent[0]['status'],503)
 async def test_reads_health_logout_unchanged(self):
  for p in ('/health','/keluar','/pembelian','/aset-tetap'):
   scope,calls,sent=await self.dispatch('GET',p);self.assertEqual(calls,[scope]);self.assertFalse(sent)
 async def test_canonical_login_delegated_without_auth_implementation(self):
  scope,calls,sent=await self.dispatch('POST','/login');self.assertEqual(calls,[scope]);self.assertFalse(sent)
 async def test_company_selection_and_logout_remain_canonical(self):
  for path in ('/perusahaan','/logout'):
   scope,calls,sent=await self.dispatch('POST',path);self.assertEqual(calls,[scope]);self.assertFalse(sent)
   _,calls,sent=await self.dispatch('POST',path,b'/%'+path[1:].encode());self.assertFalse(calls);self.assertEqual(sent[0]['status'],503)
 async def test_login_alias_does_not_bypass(self):
  _,calls,sent=await self.dispatch('POST','/login',b'/%6cogin');self.assertFalse(calls);self.assertEqual(sent[0]['status'],503)
 async def test_websocket_denied(self):
  _,calls,sent=await self.dispatch('GET','/ws',kind='websocket');self.assertFalse(calls);self.assertEqual(sent,[{'type':'websocket.close','code':1008}])
 def test_only_fixed_application_targets(self):
  with patch.dict(os.environ,{},clear=True):self.assertEqual(m.server_target(),['app.main:app'])
  with patch.dict(os.environ,{'LAJUR_RECOVERY_MODE':'readonly-v1'},clear=True):self.assertEqual(m.server_target(),['app.recovery_boundary434:create_app','--factory'])
  with patch.dict(os.environ,{'LAJUR_RECOVERY_MODE':'unknown'},clear=True),self.assertRaises(RuntimeError):m.server_target()
if __name__=='__main__':unittest.main()

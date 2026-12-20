"""New shared-default adapter boundary cases; native SQL/journals tested separately."""
import sys,unittest
from pathlib import Path
from uuid import UUID
from types import SimpleNamespace
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import purchase_defaults224 as d
A='11111111-1111-4111-8111-111111111111';B='22222222-2222-4222-8222-222222222222';K='33333333-3333-4333-8333-333333333333'
class Connection:
 autocommit=False
 def __init__(self,value=None,error=None):self.value=value;self.error=error;self.calls=[]
 def execute(self,sql,params=()):
  self.calls.append((sql,params))
  if self.error:raise self.error
  return SimpleNamespace(fetchone=lambda:(self.value,))
class DatabaseFailure(Exception):
 def __init__(self,state):self.sqlstate=state;super().__init__('synthetic details must not reach the operator')
def profile(**kw):return dict(company_id=A,revision=3,advance_account='1131',payable_account='2100',**kw)
class Defaults224(unittest.TestCase):
 def test_one_canonical_read_binds_both_adapters_without_touching_nonce_amount_or_cash(self):
  c=Connection(profile());p=d.resolve(c,A,revision=3);self.assertEqual(len(c.calls),1)
  old=dict(permintaan=K,jumlah='2000000',akun_kas='1110',akun_dp='')
  asset=d.bind(p,old,advance='akun_dp',payable='akun_utang')
  goods=d.bind(p,dict(request_id=K,amount_minor='2000000',cash_account='1110'),advance='advance_account',payable='payable_account')
  self.assertEqual((asset['akun_dp'],asset['akun_utang']),(goods['advance_account'],goods['payable_account']))
  self.assertEqual((asset['permintaan'],asset['jumlah'],asset['akun_kas']),(K,'2000000','1110'));self.assertEqual(old['akun_dp'],'')
 def test_foreign_company_and_stale_preview_fail_closed(self):
  with self.assertRaises(d.AccessDenied):d.resolve(Connection(profile()),B)
  for revision in(2,True):
   with self.assertRaises(d.StaleDefault):d.resolve(Connection(profile()),A,revision=revision)
 def test_no_mapping_and_invalid_server_shape_offer_no_manual_fallback(self):
  with self.assertRaises(d.SetupRequired):d.resolve(Connection(),A)
  for value in(dict(company_id=A),{**profile(),'revision':True},{**profile(),'advance_account':'2100'}):
   with self.assertRaises(d.DefaultAccountError):d.resolve(Connection(value),A)
 def test_client_account_override_is_rejected_for_both_parameter_shapes(self):
  p=d.resolve(Connection(profile()),A)
  for field in('akun_dp','advance_account'):
   with self.assertRaises(d.StaleDefault):d.bind(p,{field:'1200'},advance=field)
  with self.assertRaises(d.StaleDefault):d.bind(p,{'akun_utang':'other'},payable='akun_utang')
 def test_database_errors_are_typed_and_sanitized(self):
  for state,kind in [('55000',d.SetupRequired),('22023',d.InvalidDefault),('40001',d.StaleDefault),('42501',d.AccessDenied),('42883',d.DefaultAccountError)]:
   with self.assertRaises(kind)as e:d.resolve(Connection(error=DatabaseFailure(state)),A)
   self.assertNotIn('synthetic details',str(e.exception))
 def test_setting_parser_rejects_duplicates_before_save(self):
  form=FormData(dict(csrf='synthetic',company=A,permintaan=K,revisi='0',akun_dp='1131',akun_utang='2100',referensi=' explicit mapping '))
  v,p=d.parse_setup(form);self.assertEqual(p['reason'],'explicit mapping')
  with self.assertRaises(d.InvalidDefault):d.parse_setup(FormData([*form.multi_items(),('akun_dp','1200')]))
  c=Connection(dict(company_id=A,revision=1,request_id=K));r=d.save_profile(c,A,v,p)
  self.assertEqual(r['request_id'],K);self.assertEqual(c.calls[0][1],(UUID(K),0,'1131','2100','explicit mapping'))
 def test_setting_save_rejects_cross_company_before_any_database_call(self):
  v=dict(company=A,permintaan=K);p=dict(revision=0,advance_account='1131',payable_account='2100',reason='fixture');c=Connection()
  with self.assertRaises(d.AccessDenied):d.save_profile(c,B,v,p)
  self.assertEqual(c.calls,[])
 def test_write_guard_uses_same_connection_and_invokes_only_the_existing_writer_once(self):
  c=Connection(profile());calls=[]
  def writer(conn,payload):
   self.assertIs(conn,c);calls.append(payload);return 'synthetic-receipt'
  result=d.apply_with_existing_writer(c,A,dict(request_id=K,amount_minor='2000000',cash_account='1110'),
   writer,revision=3,advance='advance_account')
  self.assertEqual(result,'synthetic-receipt');self.assertEqual(len(calls),1)
  self.assertEqual(c.calls,[('SELECT lajur.kunci_akun_pembelian_default77(%s)',(3,))])
  self.assertEqual(calls[0]['request_id'],K);self.assertEqual(calls[0]['advance_account'],'1131')

 def test_write_guard_rejects_autocommit_before_any_query_or_writer(self):
  c=Connection(profile());c.autocommit=True;calls=[]
  with self.assertRaises(d.DefaultAccountError):
   d.apply_with_existing_writer(c,A,{},lambda *args:calls.append(args),revision=3,advance='advance_account')
  self.assertEqual(c.calls,[]);self.assertEqual(calls,[])
 def test_invalid_account_override_never_calls_the_financial_writer(self):
  c=Connection(profile());calls=[]
  with self.assertRaises(d.StaleDefault):
   d.apply_with_existing_writer(c,A,{'advance_account':'1200'},lambda *args:calls.append(args),revision=3,advance='advance_account')
  self.assertEqual(calls,[])

 def test_readonly_write_failure_stays_closed_before_writer(self):
  c=Connection(error=DatabaseFailure('25006'));calls=[]
  with self.assertRaises(d.DefaultAccountError)as e:
   d.apply_with_existing_writer(c,A,{},lambda *args:calls.append(args),revision=3,advance='advance_account')
  self.assertEqual(calls,[]);self.assertNotIn('synthetic details',str(e.exception))

if __name__=='__main__':unittest.main()

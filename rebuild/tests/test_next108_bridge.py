"""New private source/callback guards only. No PostgreSQL, accounting or browser assertions."""
import hashlib,importlib.util,json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'rebuild/tools'))
import next108_bridge_source as bridge,next108_source as assembly
spec=importlib.util.spec_from_file_location('shared_fixture',ROOT/'rebuild/qa/next108/shared_fixture.py');shared=importlib.util.module_from_spec(spec);spec.loader.exec_module(shared)
A=UUID('11111111-1111-4111-8111-111111111111');B=UUID('22222222-2222-4222-8222-222222222222')

def definition(path,name):
 s=(ROOT/path).read_text();start=s.index('CREATE FUNCTION lajur.'+name+'(');end=s.index('END $$;',start)+len('END $$;')
 return s[start:end].replace('CREATE FUNCTION','CREATE OR REPLACE FUNCTION',1)

class BridgeTests(unittest.TestCase):
 def test_dispatch_waits_in_canonical_order_and_routes_before_legacy_version_guard(self):
  d=definition('rebuild/migrations/0063_otomasi_aset.sql','jalankan_susut_aset62');out=bridge.dispatch(d)
  self.assertLess(out.index('p_versi NOT BETWEEN 1 AND 1000000'),out.index('bridge_result:='));self.assertLess(out.index('714602983771'),out.index('bridge_result:='));self.assertLess(out.index('bridge_result:='),out.index('p_versi IS DISTINCT FROM 1'))
  self.assertLess(out.index('FOR UPDATE;'),out.index('_aset_susut_lama_berlaku'));self.assertLess(out.index('_aset_susut_lama_berlaku'),out.index('SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal)'))
  self.assertNotIn('GRANT ',out);self.assertEqual(out.count('_jalankan_susut_penyesuaian('),1)
 def test_selector_filters_legacy_and_combines_with_one_bounded_new_source(self):
  d=definition('rebuild/migrations/0063_otomasi_aset.sql','aset_susut_jatuh_tempo62');out=bridge.selector(d)
  self.assertIn('legacy_jobs(job)AS(',out);self.assertIn('SELECT job FROM legacy_jobs UNION ALL SELECT value',out);self.assertIn('IS DISTINCT FROM t::text',out)
  self.assertEqual(out.count('_aset_susut_penyesuaian_jatuh_tempo('),1);self.assertIn('LIMIT p_batas',out);self.assertIn('_aset_susut_lama_berlaku(t,j.aset_id,j.due_day)IS TRUE',out)
 def test_number_resolver_preserves_old_oid_and_rejects_ambiguous_null_or_foreign_claim(self):
  d=definition('backend/migrations/0071_supplier_money_numbers.sql','_sumber_nomor_jurnal37');out=bridge.number(d)
  self.assertIn('CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(',out);self.assertNotIn('ALTER FUNCTION',out)
  self.assertEqual(out.count('_sumber_jurnal_penyesuaian('),1);self.assertIn('LIMIT 2 LOOP',out);self.assertIn("old.mesin<>'LAMA'",out);self.assertIn('fresh.mesin IS NULL',out);self.assertIn('(p_perusahaan,fresh.asal_jurnal)',out)
 def test_stale_or_duplicated_anchor_fails_before_source_generation(self):
  d=definition('rebuild/migrations/0063_otomasi_aset.sql','jalankan_susut_aset62')
  for bad in[d.replace('DECLARE t uuid;','DECLARE company uuid;'),d+d]:
   with self.assertRaises(ValueError):bridge.dispatch(bad)
  with self.assertRaises(ValueError):bridge.normalized_definition('CREATE FUNCTION f AS $x$BEGIN $$ END$x$;')
 def test_registry_and_partial_inputs_cannot_become_installer(self):
  for purpose in('beta','fixture','deploy'):
   with self.assertRaises(assembly.NotReady):assembly.assembled(purpose=purpose,manifest={})
  with self.assertRaises(assembly.NotReady):assembly.prepare_private(dict(base_sha=assembly.BASE,status='REVIEWED_PRIVATE_INPUTS',fragments={}))
 def test_source_metadata_pin_owner_and_acl_are_required(self):
  rows={bridge.DISPATCH:definition('rebuild/migrations/0063_otomasi_aset.sql','jalankan_susut_aset62'),bridge.SELECTOR:definition('rebuild/migrations/0063_otomasi_aset.sql','aset_susut_jatuh_tempo62'),bridge.NUMBER:definition('backend/migrations/0071_supplier_money_numbers.sql','_sumber_nomor_jurnal37')}
  meta=dict(base_sha=bridge.BASE,functions={k:dict(definition=v,sha256=hashlib.sha256(v.encode()).hexdigest(),owner='lajur_pilot_owner',acl=[])for k,v in rows.items()})
  pin=lambda:hashlib.sha256(json.dumps(meta,sort_keys=True,separators=(',',':')).encode()).hexdigest()
  out=bridge.prepare(meta,expected_metadata_sha256=pin());self.assertEqual(out['status'],'PRIVATE_UNSEALED_BRIDGE_SOURCE');self.assertIn('mode=\'ExclusiveLock\'',out['worker_sql']);self.assertIn('p.proowner',out['worker_sql']);self.assertIn('r.acl',out['worker_sql']);self.assertIn('Hook aset native belum lengkap',out['worker_sql'])
  with self.assertRaises(ValueError):bridge.prepare(meta,expected_metadata_sha256='0'*64)
  meta['functions'][bridge.NUMBER]['owner']='unexpected_owner'
  with self.assertRaises(ValueError):bridge.prepare(meta,expected_metadata_sha256=pin())

class Conn:
 def __init__(self,role,company,valid=True):self.role=role;self.company=company;self.valid=valid;self.info=SimpleNamespace(transaction_status=0);self.calls=[];self.closed=False
 def execute(self,q,*args):self.calls.append(q);return self
 def fetchall(self):return[(self.role,self.role,self.valid,'repeatable read','on',self.company)]
 def close(self):self.closed=True

class CallbackTests(unittest.TestCase):
 def fixture(self,root,pin=None,factory=lambda _:None):return shared.Callbacks(root,expected_sha256=pin,connection_factory=factory,companies={'lajur_pilot_a':A,'lajur_pilot_b':B})
 def module(self,root,code):
  p=Path(root)/'rebuild/qa/reports108/shared_fixture_caller.py';p.parent.mkdir(parents=True);p.write_text(code);return p
 def test_missing_callback_is_explicit_and_required_callback_holds(self):
  with tempfile.TemporaryDirectory()as root:
   c=self.fixture(root);self.assertEqual(c.run(shared.STAGES[0],dict(company_id=str(A)),required=False)['status'],'NOT_PROVIDED_NOT_VERIFIED')
   with self.assertRaises(ValueError):c.run(shared.STAGES[0],dict(company_id=str(A)),required=True)
 def test_stale_pin_and_foreign_receipt_cannot_execute_callback(self):
  with tempfile.TemporaryDirectory()as root:
   p=self.module(root,"raise AssertionError('unreviewed source executed')\n");c=self.fixture(root,'0'*64)
   with self.assertRaises(ValueError):c.run(shared.STAGES[0],dict(company_id=str(A)),required=True)
   with self.assertRaises(PermissionError):c.run(shared.STAGES[0],dict(company_id='33333333-3333-4333-8333-333333333333'),required=True)
 def test_staff_context_is_fresh_scoped_read_only_and_always_closed(self):
  conn=Conn('lajur_pilot_a',A);c=self.fixture('.',factory=lambda _:conn)
  with c.staff_rr('lajur_pilot_a')as active:self.assertIs(active,conn)
  self.assertEqual(conn.calls[0],'BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');self.assertEqual(conn.calls[-1],'ROLLBACK');self.assertTrue(conn.closed)
  with self.assertRaises(PermissionError):
   with c.staff_rr('postgres'):pass
  bad=Conn('lajur_pilot_a',B);c=self.fixture('.',factory=lambda _:bad)
  with self.assertRaises(PermissionError):
   with c.staff_rr('lajur_pilot_a'):pass
  self.assertTrue(bad.closed)
 def test_reviewed_callback_result_binds_receipt_and_propagates_failed_checks(self):
  code="def verify_schema75_readonly(staff,receipt):\n with staff('lajur_pilot_a') as c: c.execute('SELECT 1')\n return dict(status='DRAFT',coverage='PARTIAL',release_ready=False,combined_successor_http_ready=False,checks=[dict(name='transport plumbing only; not DB proof',status='PASS')])\n"
  with tempfile.TemporaryDirectory()as root:
   p=self.module(root,code);conn=Conn('lajur_pilot_a',A);c=self.fixture(root,hashlib.sha256(p.read_bytes()).hexdigest(),lambda _:conn)
   result=c.run(shared.STAGES[0],dict(company_id=str(A)),required=True);self.assertEqual(result['status'],'VERIFIED_CALLER_DELTA');self.assertEqual(len(result['receipt_sha256']),64)
   with self.assertRaises(ValueError):c.run(shared.STAGES[1],dict(company_id=str(A)),required=True)
if __name__=='__main__':unittest.main()

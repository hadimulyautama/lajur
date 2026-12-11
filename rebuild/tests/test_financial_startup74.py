"""Control flow only; native schema/TLS evidence is recorded separately."""
import hashlib,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import catalogue_batch95
from app import financial_startup74 as gate,payment_correction_startup73 as prior,lot_startup72 as lot,aset_gate62 as assets
class Cursor:
 def __init__(self,row):self.row=row
 def fetchone(self):return self.row
class Connection:
 def __init__(self,schema=74,overrides=None):self.schema=schema;self.overrides=overrides or{};self.calls=[]
 def execute(self,q,p=None):
  self.calls.append((q,p))
  if q in self.overrides:return Cursor(self.overrides[q])
  if self.schema>=74:
   checks=tuple(gate.catalogue_checks());plan=catalogue_batch95._plan(checks)
   if plan is not None and (q,p)==plan[0]:
    catalogues=catalogue_batch95._catalogues(checks)
    rows=[self.overrides.get(sql,(e,)) for sql,params,e in catalogues]
    if any(type(row)is not tuple or len(row)!=1 for row in rows):return Cursor(None)
    return Cursor(tuple(row[0]for row in rows))
  if q in(gate.FOOTPRINT,gate.AVAILABLE):return Cursor((self.schema>=74,))
  if q in(prior.FOOTPRINT,prior.AVAILABLE):return Cursor((self.schema>=73,))
  if q in(lot.FOOTPRINT,lot.AVAILABLE,assets.FOOTPRINT):return Cursor((True,))
  for sql,params,e in(gate.catalogue_checks()if self.schema>=74 else prior.catalogue_checks()):
   if(q,p)==(sql,params):return Cursor((e,))
  raise AssertionError('Unexpected metadata query')
class AsyncCursor:
 def __init__(self,row):self.row=row
 async def fetchone(self):return self.row.fetchone()
class AsyncConnection(Connection):
 async def execute(self,q,p=None):return AsyncCursor(super().execute(q,p))
class Contract(unittest.TestCase):
 def test_source_matches_fixture_contract_and_beta_is_blocked(self):
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
  import financial74_source as source
  _,module,_,rows=source.assembled(purpose='fixture')
  self.assertEqual(module,[gate.VERSION,gate.MIGRATION_SHA]);self.assertEqual(len(rows),70);self.assertTrue(gate.pinned())
  import tempfile
  with tempfile.TemporaryDirectory()as folder,patch.object(source,'RELEASE_PIN_PATH',Path(folder)/'missing.json'):
   with self.assertRaises((ValueError,OSError)):source.assembled(purpose='beta')
 def test_beta_requires_exact_release_payload_and_preserves_atomic_sql(self):
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
  import financial74_source as source,financial74_bundle as bundle,json,tempfile
  release=json.loads(source.RELEASE_PIN_PATH.read_text())
  self.assertEqual(source.assembled(purpose='beta')[1],[gate.VERSION,gate.MIGRATION_SHA])
  sql=bundle.beta_migration()
  self.assertEqual(sql.replace('\nSELECT pg_advisory_xact_lock(714602983771::bigint);','',1),bundle.fixture_migration())
  with tempfile.TemporaryDirectory()as folder:
   pin=Path(folder)/'stale.json';release['migration_fragments'][source.FRAGMENTS[0]]='0'*64;pin.write_text(json.dumps(release))
   with patch.object(source,'RELEASE_PIN_PATH',pin):
    with self.assertRaises(ValueError):source.assembled(purpose='beta')
 def test_metadata_contains_changed_writers_and_private_helpers(self):
  for name in('bayar_item_biaya','balik_pembayaran_item_biaya','_simpan_pembayaran27','terima_faktur_jasa','koreksi_penerimaan_jasa','simpan_penerimaan47','_snapshot_balik_pembelian26','_replay_pelunasan74','_komponen_pajak74'):
   self.assertIn(name,gate.FUNCTIONS)
  self.assertIn('asal_baris_retur74',gate.TABLES)
  for term in('proacl','proowner','relacl','policies','triggers'):self.assertIn(term,gate.CATALOG)
 def test_complete74_selects_one_successor_for_humans_system_and_health(self):
  for consumer in(gate,prior,lot,assets):self.assertTrue(consumer.ready(Connection()))
  self.assertIs(assets.contract(Connection()),gate);self.assertEqual(assets.health_readiness(Connection()),(True,True,True));self.assertTrue(assets.worker_ready(Connection()));self.assertTrue(assets.automatic_ready(Connection()))
  self.assertEqual(assets.system_catalogue(Connection()),gate.SYSTEM_AFTER);self.assertEqual(prior.expected_system_catalogue(Connection()),gate.SYSTEM_AFTER)
 def test_clean73_remains_exact(self):
  c=Connection(73);self.assertFalse(gate.installed(c));self.assertTrue(prior.ready(c));self.assertTrue(lot.ready(c));self.assertIs(assets.contract(c),prior)
 def test_each_metadata_drift_closes_candidate(self):
  for q,p,e in gate.catalogue_checks():self.assertFalse(gate.ready(Connection(overrides={q:(not e if type(e)is bool else None,)})),hashlib.sha256(q.encode()).hexdigest())
 def test_partial74_never_uses_legacy_contract(self):
  with patch.object(gate,'MIGRATION_SHA',None):
   self.assertFalse(prior.ready(Connection()));self.assertFalse(lot.ready(Connection()))
   with self.assertRaises(ValueError):assets.contract(Connection())
   with self.assertRaises(ValueError):prior.expected_system_catalogue(Connection())
 def test_malformed_presence_is_not_clean_absence(self):
  for row in(None,(),(1,),(None,),[True]):
   with self.assertRaises(ValueError):gate.installed(Connection(overrides={gate.FOOTPRINT:row}))
 def test_catalogue_is_pure_and_does_not_call_runtime_predecessor(self):
  with patch.object(prior,'ready',side_effect=AssertionError('No recursive readiness')):
   self.assertTrue(gate.pinned());checks=list(gate.catalogue_checks())
  self.assertEqual(len(checks),len({q for q,p,e in checks}))
class AsyncContract(unittest.IsolatedAsyncioTestCase):
 async def test_same74_contract_for_async_consumers(self):
  for consumer in(gate,prior,lot,assets):self.assertTrue(await consumer.async_ready(AsyncConnection()))
 async def test_absent74_uses73(self):self.assertTrue(await assets.async_ready(AsyncConnection(73)))
 async def test_partial74_fails_without_fallback(self):
  with patch.object(gate,'MIGRATION_SHA',None):self.assertFalse(await assets.async_ready(AsyncConnection()));self.assertFalse(await prior.async_ready(AsyncConnection()))
if __name__=='__main__':unittest.main()

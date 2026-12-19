"""Company execution contract: no employee credentials, explicit audit and recovery."""
import asyncio,json,os,sys,unittest
from pathlib import Path
from uuid import uuid4
from datetime import date
from unittest.mock import patch,AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import db,biaya_dimuka_runner as runner,otomasi_perusahaan_gate as gate,biaya_dimuka_web as routes,biaya_dimuka_tampilan as view
class Credentials(unittest.TestCase):
 def test_system_never_falls_back_to_a_staff_credential(self):
  with patch.dict(os.environ,{'LAJUR_ROLE_PASSWORDS_JSON':json.dumps({'lajur_sistem_a':'staff-secret'}),'LAJUR_SYSTEM_PASSWORDS_JSON':'{}'}):
   with self.assertRaises(ValueError):db.system_password('lajur_sistem_a')
 def test_duplicate_or_empty_system_secret_fails_closed(self):
  for raw in ['{"lajur_sistem_a":"a","lajur_sistem_a":"b"}','{"lajur_sistem_a":""}','[]','broken']:
   with patch.dict(os.environ,{'LAJUR_SYSTEM_PASSWORDS_JSON':raw}):
    with self.assertRaises(ValueError):db.system_password('lajur_sistem_a')
 def test_human_role_is_not_a_system_role(self):
  with patch.dict(os.environ,{'LAJUR_SYSTEM_PASSWORDS_JSON':'{"lajur_pilot_a":"x"}'}):
   with self.assertRaises(ValueError):db.system_password('lajur_pilot_a')
 def test_valid_system_mapping_is_separate(self):
  with patch.dict(os.environ,{'LAJUR_SYSTEM_PASSWORDS_JSON':'{"lajur_sistem_a":"system-secret"}'}):self.assertEqual(db.system_password('lajur_sistem_a'),'system-secret')
class Cursor:
 def __init__(self,rows):self.rows=rows
 async def fetchone(self):return self.rows[0]if self.rows else None
 async def fetchall(self):return self.rows
class Transport:
 def __init__(self):
  self.roles=['lajur_sistem_a','lajur_sistem_b'];self.companies={r:uuid4()for r in self.roles}
  self.queues={r:[dict(akar=str(uuid4()),versi=1,ordinal=1)for _ in range(12)]for r in self.roles}
  self.opened=[];self.closed=[];self.writes=[];self.health=[]
 async def connect(self,role=None):
  owner=self;owner.opened.append(role)
  class Connection:
   async def execute(self,q,p=()):
    if 'FROM lajur.prinsipal'in q:raise AssertionError('Do not discover human principals')
    if 'FROM lajur.eksekutor_perusahaan41'in q:return Cursor([(r,owner.companies[r])for r in owner.roles if r>p[0]])
    if 'registri_otomasi_perusahaan41'in q:return Cursor([(gate.MIGRATION_SHA,)])
    if 'catat_kesehatan_otomasi41'in q:owner.health.append(p);return Cursor([(None,)])
    if 'jatuh_tempo41'in q:return Cursor([(v,)for v in owner.queues[role]if v['akar']not in{str(x)for x in p[1]}][:1])
    if 'jalankan_pengakuan41'in q:owner.writes.append((role,p));return Cursor([({'jenis':'berhasil'},)])
    return Cursor([(None,)])
   async def commit(self):pass
   async def close(self):owner.closed.append(role)
  return Connection()
class Worker(unittest.IsolatedAsyncioTestCase):
 async def test_ten_distinct_events_fair_across_companies_without_human_binding(self):
  t=Transport()
  with patch.object(gate,'async_ready',AsyncMock(return_value=True)):
   out=await runner.tick(runner.State(),asyncio.Event(),connect=t.connect)
  self.assertEqual(out['committed'],10);self.assertEqual([r for r,p in t.writes],t.roles*5)
  self.assertTrue(all(len(p)==4 for r,p in t.writes));self.assertEqual(len({str(p[0])for r,p in t.writes}),10)
  self.assertCountEqual(t.opened,t.closed);self.assertEqual(len(t.health),2)
 async def test_missing_one_company_credential_does_not_stop_the_other(self):
  t=Transport();original=t.connect
  async def connect(role=None):
   if role==t.roles[0]:raise ValueError('System configuration unavailable')
   return await original(role)
  with patch.object(gate,'async_ready',AsyncMock(return_value=True)):
   out=await runner.tick(runner.State(),asyncio.Event(),connect=connect)
  self.assertGreater(out['committed'],0);self.assertTrue(all(r==t.roles[1]for r,p in t.writes))
  self.assertIn((t.companies[t.roles[0]],'prepaid41','gangguan','konfigurasi'),t.health)
 async def test_not_ready_never_opens_an_executor(self):
  t=Transport()
  with patch.object(gate,'async_ready',AsyncMock(return_value=False)):
   out=await runner.tick(runner.State(),asyncio.Event(),connect=t.connect)
  self.assertTrue(out['not_ready']);self.assertEqual(t.writes,[]);self.assertEqual(t.opened,[None]);self.assertEqual(t.closed,[None])
class ManualGuard(unittest.TestCase):
 def scenario(self):return dict(aksi='buat',id=uuid4(),tanggal=date(2026,1,1)),dict(pelaksana='sistem',jumlah_berhasil=3)
 def connection(self,opened=True):
  class C:
   def execute(self,q,p):
    if 'session_user'in q:raise AssertionError('Do not require an old employee')
    class Row:
     def fetchone(self):return(opened,)
     def fetchall(self):return[(day,opened)for day in p[0]]
    return Row()
  return C()
 def test_other_current_admin_can_correct_without_assignment(self):
  row,state=self.scenario()
  with patch.object(routes.correction,'configured',return_value=True),patch.object(routes.domain,'current_success',return_value=[]):self.assertEqual(routes.hold(self.connection(),row,state),'')
 def test_kill_switch_kept_for_financial_corrections(self):
  row,state=self.scenario()
  with patch.object(routes.correction,'configured',return_value=False):self.assertIn('belum tersedia',routes.hold(self.connection(),row,state))
 def test_closed_period_still_blocks(self):
  row,state=self.scenario()
  with patch.object(routes.correction,'configured',return_value=True),patch.object(routes.domain,'current_success',return_value=[]):self.assertIn('terkunci',routes.hold(self.connection(False),row,state))
class Audit(unittest.TestCase):
 def event(self,origin):return dict(id=uuid4(),ordinal=2,waktu='2026-12-05T00:00:00Z',snapshot=dict(asal_pelaksanaan=origin,nomor='BDM-2026-000001',versi=2,total=10001,jumlah_bulan=3))
 def test_only_automatic_receipt_is_called_system(self):
  self.assertIn('Sistem',view.execution_audit(self.event('otomatis')))
  self.assertNotIn('Sistem',view.execution_audit(self.event('koreksi')))
  self.assertIn('historis',view.execution_audit(self.event(None)))
class StartupContract(unittest.TestCase):
 def test_runtime_contract_matches_persistent_system_gate(self):
  from app import otomasi_perusahaan_startup41 as c
  self.assertEqual((c.VERSION,c.MIGRATION_SHA,c.CATALOG,c.EXPECTED),(gate.VERSION,gate.MIGRATION_SHA,gate.CATALOG,gate.EXPECTED))
 def test_cooldown_visible_then_waiting_without_requesting_a_new_post(self):
  from datetime import datetime,timedelta,timezone
  state=dict(status='tertahan',terakhir_gagal=dict(alasan='periode'),coba_lagi_setelah=datetime.now(timezone.utc)+timedelta(minutes=5))
  self.assertIn('Menunggu coba ulang sampai',view.status_text(state));self.assertIn('WIB',view.status_text(state))
  state['coba_lagi_setelah']=datetime.now(timezone.utc)-timedelta(seconds=1)
  self.assertIn('Menunggu pemrosesan',view.status_text(state))
if __name__=='__main__':unittest.main()

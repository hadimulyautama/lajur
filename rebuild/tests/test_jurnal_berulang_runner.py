"""Runner policy tests use an in-memory transport, never a timer or database."""
import sys,unittest,asyncio
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch,AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import jurnal_berulang_runner as runner,jurnal_berulang_gate as gate,berulang_perusahaan_gate as company
class Cursor:
 def __init__(self,rows):self.rows=rows
 async def fetchone(self):return self.rows[0] if self.rows else None
 async def fetchall(self):return self.rows
class Transport:
 def __init__(self,counts=(20,20)):
  self.roles=['lajur_sistem_a','lajur_sistem_b'];self.companies={r:uuid4()for r in self.roles};self.health=[];self.queues={r:[dict(akar=str(uuid4()),versi=1,ordinal=1) for _ in range(n)] for r,n in zip(self.roles,counts)}
  self.opened=[];self.closed=[];self.events=[];self.commits=[];self.stop=None
 async def connect(self,role=None):
  owner=self
  class Connection:
   async def execute(self,q,p=()):
    if 'FROM lajur.prinsipal' in q:raise AssertionError('Do not discover staff for automatic execution')
    if 'FROM lajur.eksekutor_perusahaan41'in q:return Cursor([(r,owner.companies[r])for r in owner.roles if r>p[0]])
    if 'catat_kesehatan_otomasi41'in q:owner.health.append(p);return Cursor([(None,)])
    if 'registri_berulang_perusahaan42' in q:return Cursor([(company.MIGRATION_SHA,)])
    if 'jadwal_jatuh_tempo42' in q:
     return Cursor([(row,) for row in owner.queues[role] if row['akar'] not in {str(x) for x in p[1]}][:1])
    if 'jalankan_jurnal_berulang42' in q:
     owner.events.append((role,p));return Cursor([({'jenis':'berhasil'},)])
    return Cursor([(None,)])
   async def commit(self):owner.commits.append(role)
   async def close(self):owner.closed.append(role)
  self.opened.append(role);return Connection()
class WorkerPolicy(unittest.IsolatedAsyncioTestCase):
 async def run_tick(self,t,stop=None):
  with patch.object(company,'async_ready',AsyncMock(return_value=True)):
   return await runner.tick(runner.State(),stop or asyncio.Event(),connect=t.connect)
 async def test_max10_different_schedules_separate_roles_and_close(self):
  t=Transport();r=await self.run_tick(t)
  self.assertEqual(r['committed'],10);self.assertEqual(r['selected'],10)
  self.assertEqual(len({str(p[0]) for role,p in t.events}),10)
  self.assertEqual([role for role,p in t.events],t.roles*5)
  self.assertEqual(len(t.opened),len(t.closed));self.assertEqual(len(t.commits),22)
  self.assertEqual({p[1]for p in t.health},{'recurring41'});self.assertEqual({p[0]for p in t.health},set(t.companies.values()))
 async def test_stopped_before_tick_never_connects(self):
  t=Transport();stop=asyncio.Event();stop.set();r=await self.run_tick(t,stop)
  self.assertEqual(t.opened,[]);self.assertEqual(r['committed'],0)
 async def test_gate_failure_closes_identity_no_principal_connection(self):
  t=Transport()
  with patch.object(company,'async_ready',AsyncMock(return_value=False)):
   r=await runner.tick(runner.State(),asyncio.Event(),connect=t.connect)
  self.assertTrue(r['not_ready']);self.assertEqual(t.opened,[None]);self.assertEqual(t.closed,[None])
 async def test_short_budget_cancels_and_closes_no_posting(self):
  t=Transport()
  async def blocked(_):await asyncio.Event().wait()
  with patch.object(company,'async_ready',blocked),patch.object(runner,'BUDGET_SECONDS',.02):
   r=await runner.tick(runner.State(),asyncio.Event(),connect=t.connect)
  self.assertTrue(r['timed_out']);self.assertEqual(t.events,[]);self.assertEqual(t.closed,[None])
 async def test_source_error_does_not_kill_other_role(self):
  t=Transport(counts=(1,1));original=t.connect
  async def connect(role=None):
   if role==t.roles[0]:raise ValueError('test role unavailable')
   return await original(role)
  with patch.object(company,'async_ready',AsyncMock(return_value=True)):
   r=await runner.tick(runner.State(),asyncio.Event(),connect=connect)
  self.assertEqual(r['committed'],1);self.assertGreaterEqual(r['errors'],1)
 async def test_cursor_wraps_to_first_role(self):
  t=Transport(counts=(1,0));state=runner.State('zzzz')
  with patch.object(company,'async_ready',AsyncMock(return_value=True)):
   r=await runner.tick(state,asyncio.Event(),connect=t.connect)
  self.assertEqual(r['committed'],1)
 async def test_flags_require_feature_runner_manual_and_posting(self):
  with patch.dict('os.environ',{'LAJUR_JURNAL_BERULANG_ENABLED':'1','LAJUR_JURNAL_BERULANG_RUNNER_ENABLED':'0'}):self.assertFalse(runner.enabled())
  with patch.dict('os.environ',{'LAJUR_JURNAL_BERULANG_ENABLED':'0','LAJUR_JURNAL_BERULANG_RUNNER_ENABLED':'1'}):self.assertFalse(runner.enabled())
  with patch.dict('os.environ',{'LAJUR_POSTING_ENABLED':'1','LAJUR_JURNAL_MANUAL_ENABLED':'1','LAJUR_JURNAL_BERULANG_ENABLED':'1','LAJUR_JURNAL_BERULANG_RUNNER_ENABLED':'1'}):self.assertTrue(runner.enabled())
  with patch.dict('os.environ',{'LAJUR_POSTING_ENABLED':'1','LAJUR_JURNAL_MANUAL_ENABLED':'0','LAJUR_JURNAL_BERULANG_ENABLED':'1','LAJUR_JURNAL_BERULANG_RUNNER_ENABLED':'1'}):self.assertFalse(runner.enabled())
  all_on=dict.fromkeys(('LAJUR_POSTING_ENABLED','LAJUR_JURNAL_MANUAL_ENABLED','LAJUR_JURNAL_BERULANG_ENABLED','LAJUR_JURNAL_BERULANG_RUNNER_ENABLED'),'1')
  for flag in all_on:
   with patch.dict('os.environ',dict(all_on,**{flag:'0'})):self.assertFalse(runner.enabled(),flag)
if __name__=='__main__':unittest.main()

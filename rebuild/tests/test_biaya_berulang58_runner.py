"""Pure in-memory transport tests; never start a real worker or database."""
import asyncio
import importlib.util
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from uuid import UUID, uuid4

APP=Path(__file__).resolve().parents[1]/'app'
FLAGS=('LAJUR_BIAYA_BERULANG_ENABLED','LAJUR_BIAYA_BERULANG_RUNNER_ENABLED',
       'LAJUR_DOKUMEN_BIAYA_ENABLED','LAJUR_POSTING_ENABLED','LAJUR_KONTAK_ENABLED',
       'LAJUR_PAJAK_ENABLED','LAJUR_BIAYA_TERUTANG_ENABLED')


def module_at(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


def load_adapter():
    """Use real shared runner and ordinary enabled() with isolated mock I/O."""
    name='biaya58_transport_contract'
    package=ModuleType(name);package.__path__=[str(APP)]
    postgres=ModuleType('psycopg')
    class DatabaseError(Exception):
        sqlstate='XX000'
    postgres.Error=DatabaseError
    postgres.AsyncConnection=SimpleNamespace(connect=AsyncMock(side_effect=AssertionError('No native DB in this test')))
    db=ModuleType(name+'.db')
    db.system_password=Mock(side_effect=AssertionError('No credential access'))
    db.role_password=Mock(side_effect=AssertionError('No staff credential access'))
    config=ModuleType(name+'.konfigurasi')
    config.database=Mock(side_effect=AssertionError('No environment connection access'))
    gate=ModuleType(name+'.biaya_berulang58_gate')
    gate.configured=lambda:os.environ.get(FLAGS[0])=='1'
    gate.runner_configured=lambda:os.environ.get(FLAGS[1])=='1'
    gate.async_ready=AsyncMock(return_value=True)
    gate.REGISTRY='SELECT lajur.registri_biaya_berulang58()'
    gate.MIGRATION_SHA='a'*64
    role=ModuleType(name+'.role_login_gate')
    partial=ModuleType(name+'.dokumen_biaya_parsial_gate')
    replacements={name:package,'psycopg':postgres,db.__name__:db,config.__name__:config,
                  gate.__name__:gate,role.__name__:role,partial.__name__:partial}
    with patch.dict(sys.modules,replacements):
        expenses=module_at(name+'.dokumen_biaya_gate',APP/'dokumen_biaya_gate.py')
        engine=module_at(name+'.jadwal_runner',APP/'jadwal_runner.py')
        adapter=module_at(name+'.biaya_berulang58_runner',APP/'biaya_berulang58_runner.py')
        for key in(expenses.__name__,engine.__name__,adapter.__name__):
            sys.modules.pop(key,None)
    return adapter,engine,gate,db,config,postgres


class Cursor:
    def __init__(self,rows):self.rows=rows
    async def fetchone(self):return self.rows[0]if self.rows else None
    async def fetchall(self):return self.rows


class Transport:
    def __init__(self,gate,counts=(20,20),outcomes=()):
        self.gate=gate;self.roles=['lajur_sistem_a','lajur_sistem_b']
        self.companies={r:uuid4()for r in self.roles}
        self.queues={r:[dict(akar=str(uuid4()),versi=1,ordinal=1)for _ in range(n)]for r,n in zip(self.roles,counts)}
        self.opened=[];self.closed=[];self.dispatched=[];self.committed=[];self.health=[];self.outcomes=list(outcomes)
        self.registry=gate.MIGRATION_SHA

    async def connect(self,role=None):
        owner=self
        class Connection:
            def __init__(self):self.pending=None;self.queue_committed=False;self.selected=False
            async def execute(self,q,p=()):
                if 'FROM lajur.prinsipal'in q:raise AssertionError('Automatic discovery must never select staff')
                if 'FROM lajur.eksekutor_perusahaan41'in q:
                    return Cursor([(r,owner.companies[r])for r in owner.roles if r>p[0]])
                if 'catat_kesehatan_biaya_berulang58'in q:
                    owner.health.append(p);return Cursor([(None,)])
                if 'registri_biaya_berulang58'in q:return Cursor([(owner.registry,)])
                if 'biaya_berulang_jatuh_tempo58'in q:
                    self.selected=True
                    return Cursor([(row,)for row in owner.queues[role]if row['akar']not in{str(x)for x in p[1]}][:1])
                if 'jalankan_biaya_berulang58'in q:
                    assert self.queue_committed,'Selection transaction must commit before dispatch'
                    assert isinstance(p[0],UUID)and isinstance(p[3],UUID)
                    result=owner.outcomes.pop(0)if owner.outcomes else'berhasil'
                    owner.dispatched.append((role,p))
                    self.pending=(role,p,result)
                    return Cursor([({'jenis':result,'ordinal':p[2]},)])
                return Cursor([(None,)])
            async def commit(self):
                if self.selected:self.queue_committed=True
                if self.pending:
                    role,args,result=self.pending;owner.committed.append(self.pending)
                    if result=='berhasil':
                        owner.queues[role]=[r for r in owner.queues[role]if r['akar']!=str(args[0])]
                    self.pending=None
            async def close(self):
                self.pending=None
                owner.closed.append(role)
        self.opened.append(role)
        return Connection()


class ExpenseRunnerPolicy(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.runner,self.engine,self.gate,self.db,self.config,self.postgres=load_adapter()
        self.flags=patch.dict(os.environ,dict.fromkeys(FLAGS,'1'),clear=True)
        self.flags.start();self.addCleanup(self.flags.stop)

    def assert_no_native_io(self):
        self.db.system_password.assert_not_called()
        self.db.role_password.assert_not_called()
        self.config.database.assert_not_called()
        self.postgres.AsyncConnection.connect.assert_not_called()

    async def test_disabled_default_tick_and_serve_perform_no_io(self):
        connect=AsyncMock()
        with patch.dict(os.environ,{},clear=True):
            result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=connect)
            await self.runner.serve(asyncio.Event(),connect=connect)
        self.assertTrue(result['disabled'])
        self.assertEqual(result['selected'],0)
        connect.assert_not_called()
        self.gate.async_ready.assert_not_called()
        self.assert_no_native_io()

    def test_every_feature_switch_required_and_no_manual_journal_dependency(self):
        self.assertTrue(self.runner.enabled())
        for flag in FLAGS:
            with self.subTest(flag=flag),patch.dict(os.environ,{flag:'0'}):
                self.assertFalse(self.runner.enabled())
        with patch.dict(os.environ,{'LAJUR_JURNAL_MANUAL_ENABLED':'0','LAJUR_JURNAL_BERULANG_ENABLED':'0'}):
            self.assertTrue(self.runner.enabled())

    def test_spec_is_system_scoped_and_has_dedicated_health(self):
        spec=self.runner.spec()
        self.assertIs(spec.ready,self.gate.async_ready)
        self.assertEqual(spec.registry_query,self.gate.REGISTRY)
        self.assertEqual(spec.registry_sha,self.gate.MIGRATION_SHA)
        self.assertIn('biaya_berulang_jatuh_tempo58',spec.due_query)
        self.assertIn('jalankan_biaya_berulang58',spec.run_query)
        self.assertIn('catat_kesehatan_biaya_berulang58',spec.health_query)
        self.assertEqual(spec.log_tag,'biaya58')
        self.assertIn('lajur.eksekutor_perusahaan41',spec.principals_query)
        self.assertNotIn('lajur.prinsipal ',spec.principals_query)
        self.assertIsNone(spec.dispatch_args)
        self.assertTrue(spec.continue_after_progress)

    async def test_exact_gate_failure_closes_identity_before_system_connections(self):
        self.gate.async_ready.return_value=False
        t=Transport(self.gate)
        result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=t.connect)
        self.assertTrue(result['not_ready'])
        self.assertEqual(t.opened,[None]);self.assertEqual(t.closed,[None])
        self.assertEqual(t.dispatched,[])
        self.assert_no_native_io()

    async def test_at_most_ten_scoped_jobs_and_all_connections_closed(self):
        t=Transport(self.gate)
        result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=t.connect)
        self.assertEqual(result['selected'],10);self.assertEqual(result['committed'],10)
        self.assertEqual([r for r,args in t.dispatched],t.roles*5)
        self.assertEqual(len({str(args[0])for r,args in t.dispatched}),10)
        self.assertEqual(len(t.opened),len(t.closed))
        self.assertEqual({p[1]for p in t.health},{'biaya58'})
        self.assertEqual({p[0]for p in t.health},set(t.companies.values()))
        self.assertEqual(len(t.committed),10)
        self.assert_no_native_io()

    async def test_fresh_attempt_after_known_failure_keeps_financial_occurrence_identity(self):
        t=Transport(self.gate,counts=(1,0),outcomes=('gagal','berhasil'))
        state=self.runner.State()
        first=await self.runner.tick(state,asyncio.Event(),connect=t.connect)
        self.assertEqual((first['failed'],first['committed']),(1,0))
        # The mock queue now represents SQL authorizing retry after its backoff.
        # This test neither advances a real clock nor bypasses the SQL due reader.
        second=await self.runner.tick(state,asyncio.Event(),connect=t.connect)
        self.assertEqual((second['failed'],second['committed']),(0,1))
        self.assertEqual(len(t.dispatched),2)
        previous,current=t.dispatched[0][1],t.dispatched[1][1]
        self.assertEqual(previous[:3],current[:3])
        self.assertNotEqual(previous[3],current[3])
        self.assertEqual(len(t.opened),len(t.closed))
        self.assert_no_native_io()

    async def test_stopped_tick_never_connects(self):
        stop=asyncio.Event();stop.set();connect=AsyncMock()
        result=await self.runner.tick(self.runner.State(),stop,connect=connect)
        self.assertEqual(result['selected'],0);connect.assert_not_called()

    async def test_bad_registry_cannot_dispatch_or_unlock_gate(self):
        t=Transport(self.gate,counts=(1,0));t.registry='b'*64
        result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=t.connect)
        self.assertEqual(result['committed'],0);self.assertGreater(result['errors'],0)
        self.assertEqual(t.dispatched,[]);self.assertEqual(len(t.opened),len(t.closed))

    async def test_one_unavailable_system_does_not_fall_back_to_staff(self):
        t=Transport(self.gate,counts=(1,1));original=t.connect
        async def connect(role=None):
            if role==t.roles[0]:raise ValueError('Synthetic unavailable System')
            return await original(role)
        result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=connect)
        self.assertEqual(result['committed'],1)
        self.assertEqual({r for r,args in t.dispatched},{t.roles[1]})
        self.assert_no_native_io()

    async def test_unexpected_errors_propagate_without_adapter_catch_or_retry(self):
        engine_error=RuntimeError('Synthetic invariant')
        with patch.object(self.engine,'tick',AsyncMock(side_effect=engine_error))as tick:
            with self.assertRaises(RuntimeError):
                await self.runner.tick(self.runner.State(),asyncio.Event(),connect=AsyncMock())
        self.assertEqual(tick.await_count,1)

    async def test_serve_delegates_shared_loop_with_system_connection_default(self):
        stop=asyncio.Event();state=self.runner.State()
        with patch.object(self.engine,'serve',AsyncMock())as serve:
            await self.runner.serve(stop,state)
        self.assertEqual(serve.await_count,1)
        self.assertIs(serve.call_args.kwargs['connect'],self.engine.system_connection)
        self.assertIs(serve.call_args.args[0],stop);self.assertIs(serve.call_args.args[2],state)


if __name__=='__main__':
    unittest.main()

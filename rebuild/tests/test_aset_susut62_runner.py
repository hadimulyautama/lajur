"""Pure System transport tests. No real DB, worker, credentials or production clock."""
import asyncio,importlib.util,os,sys,unittest
from pathlib import Path
from types import ModuleType,SimpleNamespace
from unittest.mock import AsyncMock,Mock,patch
from uuid import UUID,uuid4

APP=Path(__file__).resolve().parents[1]/'app'
FLAGS=('LAJUR_ASET_TETAP_ENABLED','LAJUR_ASET_TETAP_WRITE_ENABLED','LAJUR_ASET_SUSUT_RUNNER_ENABLED','LAJUR_POSTING_ENABLED')


def module_at(name,path):
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod;spec.loader.exec_module(mod);return mod


def load_adapter():
    name='aset62_system_transport';package=ModuleType(name);package.__path__=[str(APP)]
    postgres=ModuleType('psycopg')
    class DatabaseError(Exception):sqlstate='XX000'
    postgres.Error=DatabaseError
    postgres.AsyncConnection=SimpleNamespace(connect=AsyncMock(side_effect=AssertionError('Native DB forbidden')))
    db=ModuleType(name+'.db');db.system_password=Mock(side_effect=AssertionError('No credentials'));db.role_password=Mock(side_effect=AssertionError('No staff credentials'))
    config=ModuleType(name+'.konfigurasi');config.database=Mock(side_effect=AssertionError('No connection configuration'))
    prior=ModuleType(name+'.aset_startup62');prior.async_ready=AsyncMock(side_effect=AssertionError('Runner must use successor67 metadata'))
    prior.REGISTRY='SELECT lajur.registri_aset_tetap62()';prior.MIGRATION_SHA='b'*64;prior.FOOTPRINT='SELECT false'
    legacy=ModuleType(name+'.aset_startup63');legacy.async_ready=AsyncMock(side_effect=AssertionError('Runner must use successor67 metadata'));legacy.FOOTPRINT='SELECT false';legacy.MIGRATION_SHA='b'*64
    dependency=ModuleType(name+'.aset_startup64');dependency.async_ready=AsyncMock(side_effect=AssertionError('Worker67 must reject predecessor64'));dependency.FOOTPRINT='SELECT false';dependency.MIGRATION_SHA='b'*64
    purchasing=ModuleType(name+'.aset_startup65');purchasing.async_ready=AsyncMock(side_effect=AssertionError('Worker67 must reject predecessor65'));purchasing.FOOTPRINT='SELECT false';purchasing.MIGRATION_SHA='b'*64
    tax=ModuleType(name+'.aset_startup66');tax.async_ready=AsyncMock(side_effect=AssertionError('Worker67 must reject predecessor66'));tax.FOOTPRINT='SELECT false';tax.MIGRATION_SHA='b'*64
    metadata=ModuleType(name+'.pengadaan_startup67');metadata.async_ready=AsyncMock(return_value=True)
    metadata.REGISTRY='SELECT lajur.registri_pengadaan67()';metadata.MIGRATION_SHA='a'*64;metadata.prior=tax;metadata.FOOTPRINT='SELECT true'
    receiving=ModuleType(name+'.receiving_startup68');receiving.async_ready=AsyncMock(side_effect=AssertionError('Legacy67 fixture must not select receiving68'));receiving.FOOTPRINT='SELECT false';receiving.MIGRATION_SHA='8'*64
    settlements=ModuleType(name+'.purchasing_startup69');settlements.async_ready=AsyncMock(side_effect=AssertionError('Legacy67 fixture must not select settlements69'));settlements.FOOTPRINT='SELECT false';settlements.MIGRATION_SHA='9'*64
    # This transport fixture deliberately represents exact67. New module
    # imports must stay synthetic and explicitly absent, never load real newer
    # catalogue code against the intentionally minimal predecessor stubs.
    advances=ModuleType(name+'.advances_startup70');advances.async_ready=AsyncMock(side_effect=AssertionError('Legacy67 fixture must not select advances70'));advances.FOOTPRINT='SELECT false';advances.MIGRATION_SHA='7'*64
    money=ModuleType(name+'.supplier_money_startup71');money.async_ready=AsyncMock(side_effect=AssertionError('Legacy67 fixture must not select supplier money71'));money.FOOTPRINT='SELECT false';money.MIGRATION_SHA='6'*64
    lot=ModuleType(name+'.lot_startup72');lot.async_ready=AsyncMock(side_effect=AssertionError('Legacy67 fixture must not select lot72'));lot.FOOTPRINT='SELECT false';lot.MIGRATION_SHA='5'*64
    def presence(row):
        if type(row)is not tuple or len(row)!=1 or type(row[0])is not bool:raise ValueError('Invalid synthetic successor presence')
        return row[0]
    lot._presence=presence
    correction=ModuleType(name+'.payment_correction_startup73');correction.FOOTPRINT='SELECT false';correction._presence=presence;correction.async_ready=AsyncMock(side_effect=AssertionError('Legacy67 fixture must not select correction73'))
    financial=ModuleType(name+'.financial_startup74');financial.FOOTPRINT='SELECT false';financial._presence=presence;financial.async_ready=AsyncMock(side_effect=AssertionError('Legacy67 fixture must not select financial74'))
    metadata.predecessors=(prior,legacy,dependency,purchasing,tax,receiving,settlements,advances,money,lot,correction,financial)
    replacements={name:package,'psycopg':postgres,db.__name__:db,config.__name__:config,prior.__name__:prior,legacy.__name__:legacy,dependency.__name__:dependency,purchasing.__name__:purchasing,tax.__name__:tax,metadata.__name__:metadata,receiving.__name__:receiving,settlements.__name__:settlements,advances.__name__:advances,money.__name__:money,lot.__name__:lot,correction.__name__:correction,financial.__name__:financial}
    with patch.dict(sys.modules,replacements):
        gate=module_at(name+'.aset_gate62',APP/'aset_gate62.py')
        engine=module_at(name+'.jadwal_runner',APP/'jadwal_runner.py')
        adapter=module_at(name+'.aset_susut62_runner',APP/'aset_susut62_runner.py')
        for key in(gate.__name__,engine.__name__,adapter.__name__):sys.modules.pop(key,None)
    return adapter,engine,metadata,db,config,postgres


class Cursor:
    def __init__(self,rows):self.rows=rows
    async def fetchone(self):return self.rows[0]if self.rows else None
    async def fetchall(self):return self.rows


class Transport:
    def __init__(self,metadata,postgres,counts=(20,20),outcomes=(),lost_commit=False):
        self.metadata=metadata;self.postgres=postgres;self.roles=['lajur_sistem_a','lajur_sistem_b']
        self.companies={role:uuid4()for role in self.roles}
        self.queues={role:[dict(akar=str(uuid4()),versi=7,ordinal=n+1)for n in range(count)]for role,count in zip(self.roles,counts)}
        self.registry=metadata.MIGRATION_SHA;self.outcomes=list(outcomes);self.lost_commit=lost_commit
        self.opened=[];self.closed=[];self.dispatched=[];self.committed=[];self.health=[];self.queries=[]

    async def connect(self,role=None):
        owner=self
        class Connection:
            def __init__(self):self.pending=None;self.queue_committed=False;self.selected=False
            async def execute(self,q,p=()):
                owner.queries.append((role,q,p))
                if q==owner.metadata.FOOTPRINT:return Cursor([(True,)])
                if q=='SELECT false':return Cursor([(False,)])
                if 'FROM lajur.prinsipal'in q:raise AssertionError('No staff discovery or fallback')
                if 'FROM lajur.eksekutor_perusahaan41'in q:return Cursor([(r,owner.companies[r])for r in owner.roles if r>p[0]])
                if 'catat_kesehatan_aset62'in q:
                    assert role is None,'Health must use identity'
                    owner.health.append(p);return Cursor([(None,)])
                if 'registri_pengadaan67'in q:return Cursor([(owner.registry,)])
                if 'aset_susut_jatuh_tempo62'in q:
                    self.selected=True
                    return Cursor([(row,)for row in owner.queues[role]if row['akar']not in{str(x)for x in p[1]}][:1])
                if 'jalankan_susut_aset62'in q:
                    assert self.queue_committed,'Selection must commit before dispatch'
                    assert len(p)==4 and isinstance(p[0],UUID)and isinstance(p[3],UUID)
                    result=owner.outcomes.pop(0)if owner.outcomes else'berhasil';owner.dispatched.append((role,p));self.pending=(role,p,result)
                    return Cursor([({'jenis':result,'ordinal':p[2]},)])
                return Cursor([(None,)])
            async def commit(self):
                if self.selected:self.queue_committed=True
                if self.pending:
                    role,args,result=self.pending;owner.committed.append(self.pending)
                    if result=='berhasil':owner.queues[role]=[r for r in owner.queues[role]if r['akar']!=str(args[0])]
                    self.pending=None
                    if owner.lost_commit:
                        owner.lost_commit=False
                        raise owner.postgres.Error('Synthetic commit acknowledgement lost after durable SQL outcome')
            async def close(self):self.pending=None;owner.closed.append(role)
        self.opened.append(role);return Connection()


class AssetSystemRunner(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.runner,self.engine,self.metadata,self.db,self.config,self.postgres=load_adapter()
        self.flags=patch.dict(os.environ,dict.fromkeys(FLAGS,'1'),clear=True);self.flags.start();self.addCleanup(self.flags.stop)

    def no_native_io(self):
        self.db.system_password.assert_not_called();self.db.role_password.assert_not_called()
        self.config.database.assert_not_called();self.postgres.AsyncConnection.connect.assert_not_called()
        for predecessor in self.metadata.predecessors:predecessor.async_ready.assert_not_called()

    async def test_disabled_default_tick_and_serve_do_not_connect_or_inspect_metadata(self):
        connect=AsyncMock()
        with patch.dict(os.environ,{},clear=True):
            result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=connect)
            await self.runner.serve(asyncio.Event(),connect=connect)
        self.assertTrue(result['disabled']);self.assertEqual(result['selected'],0)
        connect.assert_not_called();self.metadata.async_ready.assert_not_called();self.no_native_io()

    def test_every_new_and_global_switch_required_without_human_or_manual_monthly_flag(self):
        self.assertTrue(self.runner.enabled())
        for flag in FLAGS:
            with self.subTest(flag=flag),patch.dict(os.environ,{flag:'0'}):self.assertFalse(self.runner.enabled())
        with patch.dict(os.environ,{'LAJUR_ASET_SUSUT_POSTING_FIXTURE_ENABLED':'0','LAJUR_JURNAL_MANUAL_ENABLED':'0','LAJUR_JURNAL_BERULANG_ENABLED':'0'}):
            self.assertTrue(self.runner.enabled())

    def test_spec_has_system_principals_exact_registry_and_dedicated_health(self):
        spec=self.runner.spec()
        self.assertIs(spec.ready,self.runner.gate.async_ready);self.assertEqual(spec.registry_query,self.metadata.REGISTRY);self.assertEqual(spec.registry_sha,self.metadata.MIGRATION_SHA)
        self.assertEqual(spec.registry_query,'SELECT lajur.registri_pengadaan67()');self.assertNotEqual(spec.registry_sha,self.metadata.prior.MIGRATION_SHA)
        self.assertEqual(spec.due_query,'SELECT * FROM lajur.aset_susut_jatuh_tempo62(%s,%s)')
        self.assertEqual(spec.run_query,'SELECT lajur.jalankan_susut_aset62(%s,%s,%s,%s)')
        self.assertEqual(spec.health_query,'SELECT lajur.catat_kesehatan_aset62(%s,%s,%s,%s)')
        self.assertEqual(spec.log_tag,'aset62');self.assertIs(spec.principals_query,self.engine.SYSTEM_PRINCIPALS)
        self.assertTrue(spec.continue_after_progress);self.assertIsNone(spec.dispatch_args)
        self.assertNotIn('lajur.prinsipal ',spec.principals_query)

    async def test_readiness_failure_closes_identity_without_system_dispatch(self):
        self.metadata.async_ready.return_value=False;t=Transport(self.metadata,self.postgres)
        result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=t.connect)
        self.assertTrue(result['not_ready']);self.assertEqual(t.opened,[None]);self.assertEqual(t.closed,[None]);self.assertEqual(t.dispatched,[]);self.no_native_io()

    async def test_at_most_ten_fair_company_jobs_all_connections_close(self):
        t=Transport(self.metadata,self.postgres)
        result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=t.connect)
        self.assertEqual((result['selected'],result['committed']),(10,10));self.assertEqual([r for r,args in t.dispatched],t.roles*5)
        self.assertEqual(len(t.opened),len(t.closed));self.assertEqual({p[1]for p in t.health},{'aset62'});self.assertEqual({p[0]for p in t.health},set(t.companies.values()));self.no_native_io()

    async def test_dispatch_passes_sql_selected_version_ordinal_without_date_arguments(self):
        t=Transport(self.metadata,self.postgres,counts=(1,0));t.queues[t.roles[0]][0]['ordinal']=9
        result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=t.connect)
        self.assertEqual(result['committed'],1);args=t.dispatched[0][1]
        self.assertEqual(args[1:3],(7,9));self.assertEqual(len(args),4);self.no_native_io()

    async def test_known_failure_new_sql_selection_gets_fresh_attempt_not_new_occurrence(self):
        t=Transport(self.metadata,self.postgres,counts=(1,0),outcomes=('gagal','berhasil'));state=self.runner.State()
        first=await self.runner.tick(state,asyncio.Event(),connect=t.connect);second=await self.runner.tick(state,asyncio.Event(),connect=t.connect)
        self.assertEqual((first['failed'],second['committed']),(1,1));previous,current=[x[1]for x in t.dispatched]
        self.assertEqual(previous[:3],current[:3]);self.assertNotEqual(previous[3],current[3]);self.assertEqual(len(t.opened),len(t.closed));self.no_native_io()

    async def test_uncertain_commit_never_directly_retries_dispatch_after_sql_removed_due_occurrence(self):
        t=Transport(self.metadata,self.postgres,counts=(1,0),lost_commit=True);state=self.runner.State()
        first=await self.runner.tick(state,asyncio.Event(),connect=t.connect);second=await self.runner.tick(state,asyncio.Event(),connect=t.connect)
        self.assertEqual(first['errors'],1);self.assertEqual(first['committed'],0);self.assertEqual(second['selected'],0)
        self.assertEqual(len(t.dispatched),1);self.assertEqual(len(t.committed),1);self.assertEqual(len(t.opened),len(t.closed));self.no_native_io()

    async def test_bad_registry_cannot_reach_due_query_or_dispatch(self):
        t=Transport(self.metadata,self.postgres,counts=(1,0));t.registry='b'*64
        result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=t.connect)
        self.assertGreater(result['errors'],0);self.assertEqual(result['committed'],0);self.assertEqual(t.dispatched,[])
        self.assertFalse(any('aset_susut_jatuh_tempo62'in q for r,q,p in t.queries));self.assertEqual(len(t.opened),len(t.closed))

    async def test_missing_system_does_not_fall_back_to_staff_or_another_company_session(self):
        t=Transport(self.metadata,self.postgres,counts=(1,1));original=t.connect
        async def connect(role=None):
            if role==t.roles[0]:raise ValueError('Synthetic unavailable System')
            return await original(role)
        result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=connect)
        self.assertEqual(result['committed'],1);self.assertEqual({r for r,args in t.dispatched},{t.roles[1]});self.no_native_io()

    async def test_stopped_tick_never_connects(self):
        stop=asyncio.Event();stop.set();connect=AsyncMock()
        result=await self.runner.tick(self.runner.State(),stop,connect=connect);self.assertEqual(result['selected'],0);connect.assert_not_called()

    async def test_timeout_closes_open_identity(self):
        async def delayed(c):await asyncio.sleep(.2)
        self.metadata.async_ready.side_effect=delayed;t=Transport(self.metadata,self.postgres)
        with patch.object(self.runner,'BUDGET_SECONDS',.01):result=await self.runner.tick(self.runner.State(),asyncio.Event(),connect=t.connect)
        self.assertTrue(result['timed_out']);self.assertEqual(t.opened,[None]);self.assertEqual(t.closed,[None]);self.assertEqual(t.dispatched,[])

    async def test_unexpected_invariant_error_propagates_without_adapter_retry(self):
        with patch.object(self.engine,'tick',AsyncMock(side_effect=RuntimeError('Invariant')))as tick:
            with self.assertRaises(RuntimeError):await self.runner.tick(self.runner.State(),asyncio.Event(),connect=AsyncMock())
            self.assertEqual(tick.await_count,1)

    async def test_serve_uses_shared_loop_and_system_connection_default(self):
        stop=asyncio.Event();state=self.runner.State()
        with patch.object(self.engine,'serve',AsyncMock())as serve:await self.runner.serve(stop,state)
        self.assertEqual(serve.await_count,1);self.assertIs(serve.call_args.kwargs['connect'],self.engine.system_connection)
        self.assertIs(serve.call_args.args[0],stop);self.assertIs(serve.call_args.args[2],state)
        self.assertIs(self.runner.tick.__kwdefaults__['connect'],self.engine.system_connection)

if __name__=='__main__':unittest.main()

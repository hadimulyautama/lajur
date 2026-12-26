"""No database, timers, sockets or credentials: snapshot and cancellation contracts."""
import asyncio
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.worker_metadata import ready,AsyncCatalogue
from app import jadwal_runner as engine
from types import SimpleNamespace
from unittest.mock import patch,Mock

QUERY="SELECT pinned_catalogue"
CHECKS=[(QUERY,None,"expected")]

class Cursor:
    def __init__(self,row):self.row=row
    async def fetchone(self):return self.row

class Factory:
    def __init__(self,row=("expected",)):
        self.row=row;self.opens=0;self.closes=0;self.calls=[]
    async def connect(self):
        self.opens+=1;owner=self
        class Connection:
            async def execute(self,query,params=None,**kwargs):
                owner.calls.append((query,params,kwargs))
                return Cursor(owner.row)
            async def close(self):owner.closes+=1
        return Connection()

async def valid(c):
    return await(await c.execute(QUERY)).fetchone()==("expected",)

class SnapshotPolicy(unittest.IsolatedAsyncioTestCase):
    async def test_four_validators_one_transaction_and_one_exact_query(self):
        f=Factory();factory=f.connect;called=[]
        async def validator(c):
            called.append(1);return await valid(c)
        results=await asyncio.gather(*(ready(validator,factory,CHECKS)for _ in range(4)))
        self.assertEqual(results,[True]*4);self.assertEqual(len(called),4)
        self.assertEqual((f.opens,f.closes),(1,1))
        self.assertEqual(sum(q==QUERY for q,p,k in f.calls),1)
        self.assertEqual(f.calls[0][0],"SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")

    async def test_no_positive_cache_between_batches(self):
        f=Factory();factory=f.connect
        self.assertTrue(await ready(valid,factory,CHECKS))
        f.row=("changed",)
        self.assertFalse(await ready(valid,factory,CHECKS))
        self.assertEqual((f.opens,f.closes),(2,2))
        self.assertEqual(sum(q==QUERY for q,p,k in f.calls),2)

    async def test_distinct_factories_never_share_rows_or_connections(self):
        a=Factory();b=Factory(("other",));fa=a.connect;fb=b.connect
        result=await asyncio.gather(ready(valid,fa,CHECKS),ready(valid,fb,CHECKS))
        self.assertEqual(result,[True,False]);self.assertEqual((a.opens,b.opens),(1,1))

    async def test_business_queries_are_never_cached(self):
        f=Factory();factory=f.connect
        async def validator(c):
            await(await c.execute("SELECT * FROM lajur.jurnal")).fetchone()
            return True
        await asyncio.gather(*(ready(validator,factory,CHECKS)for _ in range(4)))
        self.assertEqual(sum(q=="SELECT * FROM lajur.jurnal"for q,p,k in f.calls),4)

    async def test_missing_rows_are_never_cached(self):
        f=Factory(None);factory=f.connect
        self.assertEqual(await asyncio.gather(*(ready(valid,factory,CHECKS)for _ in range(4))),[False]*4)
        self.assertEqual(sum(q==QUERY for q,p,k in f.calls),4)

    async def test_read_error_rejects_cohort_and_closes_identity(self):
        f=Factory();factory=f.connect
        async def broken(c):raise ValueError("synthetic catalogue mismatch")
        result=await asyncio.gather(ready(valid,factory,CHECKS),ready(broken,factory,CHECKS),return_exceptions=True)
        self.assertTrue(all(isinstance(v,ValueError)for v in result))
        self.assertEqual(f.closes,1)

    async def test_cancelling_one_waiter_keeps_other_validator(self):
        f=Factory();factory=f.connect;entered=asyncio.Event();release=asyncio.Event()
        async def blocked(c):
            entered.set();await release.wait();return await valid(c)
        first=asyncio.create_task(ready(blocked,factory,CHECKS))
        second=asyncio.create_task(ready(valid,factory,CHECKS))
        await entered.wait();first.cancel();release.set()
        with self.assertRaises(asyncio.CancelledError):await first
        self.assertTrue(await second);self.assertEqual(f.closes,1)

    async def test_all_cancelled_batch_does_not_poison_next_tick(self):
        f=Factory();factory=f.connect;entered=asyncio.Event()
        async def blocked(c):
            entered.set();await asyncio.Event().wait()
        first=asyncio.create_task(ready(blocked,factory,CHECKS))
        await entered.wait();first.cancel()
        with self.assertRaises(asyncio.CancelledError):await first
        self.assertEqual(f.closes,1)
        self.assertTrue(await ready(valid,factory,CHECKS))
        self.assertEqual((f.opens,f.closes),(2,2))

    async def test_returned_metadata_is_not_mutable_shared_state(self):
        f=Factory(({"ok":True},));factory=f.connect
        async def mutate(c):
            row=await(await c.execute(QUERY)).fetchone();row[0]["ok"]=False;return True
        async def inspect(c):return (await(await c.execute(QUERY)).fetchone())[0]["ok"]
        self.assertEqual(await asyncio.gather(ready(mutate,factory,CHECKS),ready(inspect,factory,CHECKS)),[True,True])

    async def test_validator_cannot_change_shared_session_role(self):
        f=Factory();factory=f.connect
        async def invalid(c):await c.execute("SET ROLE another_company")
        with self.assertRaises(ValueError):await ready(invalid,factory,CHECKS)
        self.assertEqual(f.closes,1)
        self.assertFalse(any(q.startswith("SET ROLE") for q,p,k in f.calls))

    async def test_query_options_bypass_cache(self):
        f=Factory();factory=f.connect
        async def validator(c):
            await(await c.execute(QUERY,prepare=False)).fetchone();return True
        await asyncio.gather(ready(validator,factory,CHECKS),ready(validator,factory,CHECKS))
        self.assertEqual(sum(q==QUERY for q,p,k in f.calls),2)

class CompletionLogging(unittest.IsolatedAsyncioTestCase):
    async def test_first_success_is_logged_once_without_role_identifiers(self):
        stop=asyncio.Event();calls=[]
        async def tick(*args,**kwargs):
            calls.append(1)
            if len(calls)==3:stop.set()
            return dict(selected=0,committed=0,failed=0,errors=0,timed_out=False,health_errors=0,eligible_roles=2,scanned_roles=2)
        with patch.object(engine,'tick',tick),patch.object(engine,'POLL_SECONDS',0),patch.object(engine.RUNTIME_LOG,'info') as info:
            await engine.serve(stop,SimpleNamespace(log_tag='synthetic',continue_after_progress=False))
        self.assertEqual(info.call_count,1)
        self.assertNotIn('role_name',str(info.call_args))

    async def test_heartbeat_failure_is_reported_then_recovery_once(self):
        stop=asyncio.Event();calls=[]
        async def tick(*args,**kwargs):
            calls.append(1)
            if len(calls)==3:stop.set()
            return dict(selected=0,committed=0,failed=0,errors=0,timed_out=False,health_errors=1 if len(calls)==1 else 0)
        with patch.object(engine,'tick',tick),patch.object(engine,'POLL_SECONDS',0),patch.object(engine.RUNTIME_LOG,'info') as info,patch.object(engine.LOG,'warning') as warning:
            await engine.serve(stop,SimpleNamespace(log_tag='synthetic',continue_after_progress=False))
        self.assertEqual(warning.call_count,1);self.assertEqual(info.call_count,1)

if __name__=="__main__":unittest.main()

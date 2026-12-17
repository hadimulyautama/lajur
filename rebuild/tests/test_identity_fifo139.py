"""FIFO acquisition/lifetime delta only; synthetic raw connections, no database."""
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import os,sys,threading,time,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from psycopg.pq import TransactionStatus
from app import identity_pool118 as pool,identity_stream116 as identity

class Raw:
    def __init__(self,factory):
        self.factory=factory;self.closed=False;self._autocommit=False
        self.info=SimpleNamespace(transaction_status=TransactionStatus.IDLE)
        self.calls=[];self.bad_ping=False;self.bad_setup=factory.bad_setup
    @property
    def autocommit(self):return self._autocommit
    @autocommit.setter
    def autocommit(self,value):
        if value and self.bad_setup:raise RuntimeError('synthetic setup failure')
        self._autocommit=value
    def execute(self,q,p=None):
        if q=='SELECT 1'and self.bad_ping:raise RuntimeError('synthetic ping failure')
        self.calls.append((q,p))
        return SimpleNamespace(fetchone=lambda:(1,)if q=='SELECT 1'else('fresh',len(self.calls)))
    def close(self):
        with self.factory.lock:
            if not self.closed:self.closed=True;self.factory.live.remove(self)
    def __enter__(self):return self
    def __exit__(self,*args):self.close()

class Factory:
    def __init__(self):
        self.lock=threading.Lock();self.live=set();self.raws=[];self.peak=0
        self.fail=False;self.bad_setup=False
    def __call__(self):
        if self.fail:raise RuntimeError('synthetic connect failure')
        raw=Raw(self)
        with self.lock:
            self.live.add(raw);self.raws.append(raw);self.peak=max(self.peak,len(self.live))
        return raw

class Delta(unittest.TestCase):
    def setUp(self):
        self.factory=Factory()
        for item in [
            patch.object(pool,'_IDLE',[]),patch.object(pool,'_WAITERS',[]),
            patch.object(pool,'_ACTIVE',0),patch.object(pool,'_PID',os.getpid()),
            patch.object(pool,'_CONDITION',threading.Condition()),
            patch.object(pool,'_config_key',return_value=b'owned-synthetic-key'),
            patch.object(pool.db,'identitas',side_effect=self.factory)]:
            item.start();self.addCleanup(item.stop)
        self.addCleanup(self.finish)
    def finish(self):
        pool.close_idle()
        self.assertEqual(pool._ACTIVE,0);self.assertEqual(pool._WAITERS,[])
        self.assertFalse(self.factory.live);self.assertLessEqual(self.factory.peak,2)
    def hold(self):
        stack=ExitStack();stack.enter_context(pool.lease());return stack
    def queued(self,n):
        deadline=time.monotonic()+1.5
        while time.monotonic()<deadline:
            with pool._CONDITION:
                if len(pool._WAITERS)==n:return
            time.sleep(.001)
        self.fail('expected registered waiter count '+str(n))
    def join(self,threads,errors):
        for t in threads:t.join(2)
        self.assertFalse(any(t.is_alive()for t in threads))
        self.assertEqual(errors,[])
    def worker(self,label,order,errors,done=None,name=None):
        def work():
            try:
                with pool.lease()as c:
                    self.assertTrue(c.autocommit);order.append(label)
                if done:done.set()
            except BaseException as exc:errors.append(type(exc).__name__)
        t=threading.Thread(target=work,name=name or'borrow-'+str(label),daemon=True)
        t.start();return t

    def test_fifo_registered_waiters_share_one_returned_slot_without_barging(self):
        first,second=self.hold(),self.hold();threads=[];order=[];errors=[]
        try:
            for i in range(6):
                threads.append(self.worker(i,order,errors));self.queued(i+1)
            first.close();self.join(threads,errors)
            self.assertEqual(order,list(range(6)))
            self.assertEqual(len(self.factory.raws),2)
        finally:first.close();second.close()

    def test_delayed_oldest_is_not_overtaken_by_a_new_borrower(self):
        first,second=self.hold(),self.hold()
        signaled,allow,done=threading.Event(),threading.Event(),threading.Event()
        order=[];errors=[];threads=[]
        class Ticket:
            def __init__(self):self.event=threading.Event();self.owner=threading.current_thread().name
            def set(self):self.event.set()
            def clear(self):self.event.clear()
            def wait(self,timeout):
                result=self.event.wait(timeout)
                if result and self.owner=='oldest':
                    signaled.set()
                    if not allow.wait(1):raise RuntimeError('synthetic gate deadline')
                return result
        try:
            with patch.object(pool,'threading',SimpleNamespace(Event=Ticket)):
                threads.append(self.worker('old',order,errors,name='oldest'));self.queued(1)
                first.close();self.assertTrue(signaled.wait(1))
                threads.append(self.worker('new',order,errors,done));self.queued(2)
                self.assertFalse(done.wait(.03))
                allow.set();self.join(threads,errors)
                self.assertEqual(order,['old','new'])
        finally:allow.set();first.close();second.close()

    def test_original_three_second_deadline_removes_unclaimed_ticket(self):
        clock=SimpleNamespace(value=0.)
        with patch.object(pool,'time',SimpleNamespace(monotonic=lambda:clock.value)):
            first,second=self.hold(),self.hold()
            owner=self
            class Expired:
                def set(self):pass
                def clear(self):pass
                def wait(self,remaining):
                    owner.assertGreater(remaining,0);owner.assertLessEqual(remaining,3.)
                    clock.value+=remaining;return False
            try:
                with patch.object(pool,'threading',SimpleNamespace(Event=Expired)):
                    with self.assertRaises(TimeoutError):
                        with pool.lease():self.fail('capacity was unavailable')
                self.assertEqual(pool._ACTIVE,2);self.assertEqual(pool._WAITERS,[])
                first.close()
                with pool.lease()as c:self.assertTrue(c.autocommit)
            finally:first.close();second.close()

    def test_cancelled_waiter_cannot_leave_a_ticket_or_consume_capacity(self):
        first,second=self.hold(),self.hold()
        class Cancelled:
            def set(self):pass
            def clear(self):pass
            def wait(self,remaining):raise KeyboardInterrupt('synthetic cancellation')
        try:
            with patch.object(pool,'threading',SimpleNamespace(Event=Cancelled)):
                with self.assertRaises(KeyboardInterrupt):
                    with pool.lease():self.fail('capacity was unavailable')
            self.assertEqual(pool._ACTIVE,2);self.assertEqual(pool._WAITERS,[])
            first.close()
            with pool.lease()as c:self.assertTrue(c.autocommit)
        finally:first.close();second.close()

    def test_factory_ping_and_caller_failure_release_reservations(self):
        self.factory.fail=True
        with self.assertRaises(RuntimeError):
            with pool.lease():pass
        self.assertEqual(pool._ACTIVE,0);self.assertEqual(pool._WAITERS,[])
        self.factory.fail=False
        with pool.lease()as first:pass
        first.bad_ping=True
        with pool.lease()as second:self.assertIsNot(first,second)
        self.assertTrue(first.closed)
        with self.assertRaises(ValueError):
            with pool.lease():raise ValueError('synthetic caller failure')
        self.assertTrue(second.closed);self.assertEqual(pool._ACTIVE,0)

    def test_setup_and_return_key_failure_close_and_release(self):
        self.factory.bad_setup=True
        with self.assertRaises(RuntimeError):
            with pool.lease():pass
        self.assertTrue(self.factory.raws[-1].closed);self.assertEqual(pool._ACTIVE,0)
        self.factory.bad_setup=False
        with patch.object(pool,'_config_key',side_effect=[b'owned-synthetic-key',RuntimeError('synthetic rotation failure')]):
            with self.assertRaises(RuntimeError):
                with pool.lease():pass
        self.assertTrue(self.factory.raws[-1].closed);self.assertEqual(pool._ACTIVE,0)
        with pool.lease()as c:self.assertTrue(c.autocommit)

    def test_unchanged_idle_age_total_age_and_endpoint_key_retire_connections(self):
        clock=SimpleNamespace(value=0.)
        with patch.object(pool,'time',SimpleNamespace(monotonic=lambda:clock.value)):
            with pool.lease()as first:pass
            clock.value=16.
            with pool.lease()as second:self.assertIsNot(first,second)
            self.assertTrue(first.closed)
            clock.value=77.
            with pool.lease()as third:self.assertIsNot(second,third)
            self.assertTrue(second.closed)
            with patch.object(pool,'_config_key',return_value=b'rotated-synthetic-key'):
                with pool.lease()as fourth:self.assertIsNot(third,fourth)
            self.assertTrue(third.closed)

    def test_real_identity_facade_executes_fresh_guarded_reads_on_reused_connection(self):
        with identity.stream_reads():
            with identity.reader()as c:
                first=c.execute(identity.SESSION,('synthetic-token',)).fetchone()
                second=c.execute(identity.SESSION,('synthetic-token',)).fetchone()
                self.assertNotEqual(first,second)
        calls=[q for raw in self.factory.raws for q,p in raw.calls if q!='SELECT 1']
        self.assertEqual(len(calls),2);self.assertEqual(calls[0],calls[1])
        self.assertTrue(calls[0].startswith(identity.SESSION+' AND EXISTS('))
        self.assertTrue(all('rolcanlogin'in q and'statement_timestamp()'in q for q in calls))
        self.assertEqual(len(self.factory.raws),1)

if __name__=='__main__':unittest.main()

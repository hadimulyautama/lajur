"""Delta-only contracts for read connection lifetime and public probe decoding."""
from contextlib import contextmanager
from contextvars import Context
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import identity_stream116 as identity, public_probes116 as probes

class Raw:
    def __init__(self):self.autocommit=False;self.closed=False;self.calls=[]
    def execute(self,q,p=None):self.calls.append((q,p));return SimpleNamespace(fetchone=lambda:('fresh',len(self.calls)))
    def close(self):self.closed=True

class Delta(unittest.TestCase):
    def setUp(self):
        # Scope behavior remains isolated from the separately tested bounded pool.
        @contextmanager
        def fixture_lease():
            raw=identity.db.identitas()
            try:
                raw.autocommit=True
                yield raw
            finally:raw.close()
        item=patch.object(identity,'lease',side_effect=fixture_lease)
        item.start();self.addCleanup(item.stop)

    def test_reuse_is_one_scope_with_fresh_allowlisted_sql_and_autocommit(self):
        raw=Raw()
        with patch.object(identity.db,'identitas',return_value=raw)as factory:
            with identity.stream_reads():
                with identity.reader()as c:
                    a=c.execute(identity.SESSION,('token',)).fetchone()
                    b=c.execute(identity.SESSION,('token',)).fetchone()
                    self.assertNotEqual(a,b)
                    with self.assertRaises(ValueError):c.execute('DELETE FROM lajur.sesi')
                    self.assertTrue(raw.autocommit)
                    self.assertTrue(all('rolcanlogin' in q and 'statement_timestamp()' in q for q,p in raw.calls))
                with self.assertRaises(RuntimeError):
                    with identity.stream_reads():pass
            self.assertTrue(raw.closed);factory.assert_called_once()
            self.assertIsNone(identity._CURRENT.get())

    def test_exception_and_autocommit_setup_failure_release_connection(self):
        for failed_setup in (False,True):
            raw=Raw()
            if failed_setup:
                class Broken(Raw):
                    @property
                    def autocommit(self):return False
                    @autocommit.setter
                    def autocommit(self,value):
                        if value:raise RuntimeError('setup')
                raw=Broken()
            with patch.object(identity.db,'identitas',return_value=raw):
                with self.assertRaises(RuntimeError):
                    with identity.stream_reads():
                        with identity.reader():raise RuntimeError('load')
            self.assertTrue(raw.closed);self.assertIsNone(identity._CURRENT.get())

    def test_scope_without_authorization_read_opens_no_connection(self):
        with patch.object(identity.db,'identitas',side_effect=AssertionError('No unused connection')):
            with identity.stream_reads():pass

    def test_independent_context_has_no_identity_connection(self):
        raw=Raw()
        with patch.object(identity.db,'identitas',return_value=raw):
            with identity.stream_reads():
                self.assertIsNone(Context().run(identity._CURRENT.get))

    def test_bad_or_partial_batch_never_leaves_partial_results(self):
        for rows in ([],[(0,True)]*len(probes.KEYS),[(i,1)for i in range(len(probes.KEYS))]):
            snap=SimpleNamespace(rows={},connection=SimpleNamespace(execute=lambda q:SimpleNamespace(fetchall=lambda:rows)))
            with self.assertRaises(ValueError):probes.fill(snap,probes.KEYS[0])
            self.assertEqual(snap.rows,{})

    def test_unknown_query_does_not_prefetch_and_valid_batch_is_complete(self):
        calls=[];rows=[(i,i%2==0)for i in range(len(probes.KEYS))]
        snap=SimpleNamespace(rows={},connection=SimpleNamespace(execute=lambda q:calls.append(q)or SimpleNamespace(fetchall=lambda:rows)))
        probes.fill(snap,('unknown','null'));self.assertEqual(calls,[])
        probes.fill(snap,probes.KEYS[0]);probes.fill(snap,probes.KEYS[-1])
        self.assertEqual(len(calls),1);self.assertEqual(len(snap.rows),len(probes.KEYS))
        self.assertTrue(all(snap.rows[k]==(i%2==0,)for i,k in enumerate(probes.KEYS)))

if __name__=='__main__':unittest.main()

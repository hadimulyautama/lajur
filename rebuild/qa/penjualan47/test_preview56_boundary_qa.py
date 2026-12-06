"""Independent unit boundary checks, no PostgreSQL/ACL/HTTP proof or DB imports."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock

APP=Path(__file__).resolve().parents[2]/'app'
PACKAGE='qa_sales56_preview_boundary'

class FakeSavepoint:
    def __init__(self,conn):self.conn=conn
    def __enter__(self):
        self.conn.events.append('savepoint_enter')
        return self
    def __exit__(self,typ,value,tb):
        self.conn.events.append('savepoint_rollback'if typ else'savepoint_release')
        if typ:self.conn.aborted=False
        return False

class FakeConnection:
    def __init__(self,rollback_error=False):
        self.events=[];self.aborted=False;self.rollback_error=rollback_error
    def __enter__(self):raise AssertionError('Preview must never use committing connection context')
    def __exit__(self,*args):raise AssertionError('Preview must never commit via context exit')
    def execute(self,query,*args,**kwargs):
        if self.aborted:raise RuntimeError('aborted transaction not recovered')
        self.events.append(('execute',query,args,kwargs))
        if query=='business rejection':self.aborted=True;raise RuntimeError('business rejection')
        return ('cursor',query)
    def transaction(self):return FakeSavepoint(self)
    def commit(self):raise AssertionError('Preview must never commit')
    def rollback(self):
        self.events.append('rollback');self.aborted=False
        if self.rollback_error:raise RuntimeError('rollback failed')
    def close(self):self.events.append('close')

class PreviewBoundaryQA(unittest.TestCase):
    def setUp(self):
        package=types.ModuleType(PACKAGE);package.__path__=[str(APP)]
        self.web=types.ModuleType(PACKAGE+'.web')
        self.original={k:sys.modules.get(k)for k in(PACKAGE,PACKAGE+'.web',PACKAGE+'.penjualan47_preview')}
        sys.modules[PACKAGE]=package;sys.modules[PACKAGE+'.web']=self.web
        path=APP/'penjualan47_preview.py'
        spec=importlib.util.spec_from_file_location(PACKAGE+'.penjualan47_preview',path)
        self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)
    def tearDown(self):
        for key,value in self.original.items():
            if value is None:sys.modules.pop(key,None)
            else:sys.modules[key]=value
    def bind(self,conn):
        self.web._principal=Mock(return_value=conn)
        return self.module.connection(('actor-A','company-A','csrf'))
    def test_success_rolls_back_and_closes_without_committing_context(self):
        conn=FakeConnection()
        with self.bind(conn)as preview:
            self.assertTrue(preview.penjualan_preview)
            self.assertIsNot(preview,conn)
            self.assertFalse(hasattr(preview,'commit'))
            self.assertEqual(preview.execute('select source',('key',)),('cursor','select source'))
        self.web._principal.assert_called_once_with(('actor-A','company-A','csrf'),preview_snapshot=True)
        self.assertEqual(conn.events[-2:],['rollback','close'])
    def test_business_error_rolls_back_closes_and_remains_error(self):
        conn=FakeConnection()
        with self.assertRaisesRegex(RuntimeError,'business rejection'):
            with self.bind(conn)as preview:preview.execute('business rejection')
        self.assertEqual(conn.events[-2:],['rollback','close'])
    def test_rollback_failure_still_discards_connection(self):
        conn=FakeConnection(rollback_error=True)
        with self.assertRaisesRegex(RuntimeError,'rollback failed'):
            with self.bind(conn)as preview:preview.execute('select source')
        self.assertEqual(conn.events[-2:],['rollback','close'])
    def test_rejected_eligibility_savepoint_allows_next_action_then_outer_rollback(self):
        conn=FakeConnection()
        with self.bind(conn)as preview:
            with self.assertRaisesRegex(RuntimeError,'business rejection'):
                with preview.transaction():preview.execute('business rejection')
            self.assertEqual(preview.execute('next eligibility'),('cursor','next eligibility'))
            with preview.transaction():preview.execute('valid eligibility')
        self.assertIn('savepoint_rollback',conn.events)
        self.assertIn('savepoint_release',conn.events)
        self.assertEqual(conn.events[-2:],['rollback','close'])
        self.assertEqual(conn.events.count('rollback'),1)
    def test_two_preview_requests_get_separate_principal_connections(self):
        first=FakeConnection();second=FakeConnection()
        self.web._principal=Mock(side_effect=[first,second])
        session=('actor-A','company-A','csrf')
        with self.module.connection(session)as one:one.execute('first source')
        with self.module.connection(session)as two:two.execute('second source')
        self.assertEqual(self.web._principal.call_count,2)
        self.assertEqual(first.events[-2:],['rollback','close'])
        self.assertEqual(second.events[-2:],['rollback','close'])

if __name__=='__main__':unittest.main(verbosity=2)

"""Offline tests; not PostgreSQL or hosted acceptance."""
import unittest
from unittest.mock import patch
from contextlib import nullcontext
from types import SimpleNamespace
import disposable_target as d

PINS = dict(PROJECT='fixture-project', ENVIRONMENT='fixture-environment', SERVICE='fixture-service', VOLUME='fixture-volume')
ENV = dict(RAILWAY_PROJECT_ID='fixture-project', RAILWAY_ENVIRONMENT_ID='fixture-environment', RAILWAY_SERVICE_ID='fixture-service', RAILWAY_VOLUME_NAME='fixture-volume')
ROW = ('postgres','postgres','postgres',True,'180007','',d.PGDATA,0,0,0,0,0)

class DisposableTargetTests(unittest.TestCase):
    def test_unpinned_default_denied_even_with_empty_environment(self):
        with self.assertRaises(ValueError):d._validate_environment({})
    def test_exact_fixture_and_wrong_targets(self):
        with patch.multiple(d,**PINS):
            d._validate_environment(ENV)
            for name in ENV:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    d._validate_environment({**ENV,name:'wrong'})
    def test_socket_only_empty_default_cluster_and_admin(self):
        d._validate_snapshot(ROW)
        for index,value in ((0,'customer'),(1,'web'),(2,'web'),(3,False),(4,'180006'),(5,'*'),(6,'/other'),(7,1),(8,1),(9,1),(10,1),(11,1)):
            bad=list(ROW);bad[index]=value
            with self.subTest(index=index),self.assertRaises(ValueError):d._validate_snapshot(bad)
    def test_inspector_uses_read_only_queries_only(self):
        import psycopg
        class Connection:
            info=SimpleNamespace(host=d.SOCKET, port=5432)
            def __init__(self):self.queries=[]
            def transaction(self):return nullcontext()
            def execute(self,query):
                self.queries.append(query)
                return SimpleNamespace(fetchone=lambda:ROW)
        c=Connection()
        with patch.multiple(d,**PINS),patch.object(psycopg,'Connection',Connection),patch.dict(d.os.environ,ENV,clear=True):
            result=d.inspect(c)
        self.assertTrue(result.local_checks_passed)
        self.assertFalse(result.installation_authorized)
        self.assertEqual(c.queries[0], 'SET TRANSACTION READ ONLY')
        self.assertTrue(c.queries[1].lstrip().startswith('SELECT '))
        self.assertEqual(len(c.queries),2)
    def test_observation_never_authorizes_install(self):
        result=d.Observation(True)
        self.assertFalse(result.platform_attested)
        self.assertFalse(result.installation_authorized)

if __name__=='__main__':unittest.main()

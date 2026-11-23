"""Stub CLI tests. These do not claim a PostgreSQL restore occurred."""
from pathlib import Path
import tempfile
import hashlib
import unittest
from unittest.mock import patch
import fixture_capture_restore as f

def fake_encrypt(data,recipient):return b'cipher-'+data,hashlib.sha256(data).hexdigest()
def fake_decrypt(data,database):return data.removeprefix(b'cipher-')


class StubBackend:
    def __init__(self):self.restores=[];self.sql_calls=0;self.bad_identity=False;self.bad_post=False
    def server_identity(self,cluster):
        return ('postgres','postgres',True,'','180006' if self.bad_identity else '180007',str(cluster/'data'))
    def read_sql(self,cluster,database,sql):
        self.sql_calls+=1
        return '0' if self.bad_post and self.sql_calls>6 else '1'
    def dump_schema(self,cluster,database,maximum):return ('archive-'+database).encode()
    def restore_schema(self,cluster,database,archive):self.restores.append((cluster.name,database,archive))


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='lajur-baseline-fixture.')
        self.root=Path(self.temp.name).resolve()
        for cluster in ('one','two'):
            (self.root/cluster).mkdir(mode=0o700)
            for name in ('data','socket'):(self.root/cluster/name).mkdir(mode=0o700)
        self.backend=StubBackend()
    def tearDown(self):self.temp.cleanup()

    def test_same_fixture_archive_bytes_are_restored_and_receipt_is_nonauthorizing(self):
        with patch.object(f,'validate_envelope'),patch.object(f,'encrypt_archive',side_effect=fake_encrypt):
            envelopes,catalog,receipt=f.run_fixture(self.root,f.SOURCE,f.RESTORE,'fixture-cert',self.backend,fake_decrypt)
        self.assertEqual(self.backend.restores,[('two','postgres',b'archive-postgres'),('two','template1',b'archive-template1')])
        self.assertEqual(set(envelopes),{'postgres','template1'})
        self.assertIn(b'fixture-only',catalog)
        self.assertIs(receipt['signed'],False)
        self.assertEqual(receipt['scope'],'fixture-only-nonauthorizing')
        self.assertNotEqual(receipt['source'],receipt['restore'])

    def test_wrong_target_or_server_never_dumps_or_restores(self):
        with self.assertRaises(ValueError):f.run_fixture(self.root,f.SOURCE,f.SOURCE,'unused',self.backend,fake_decrypt)
        self.backend.bad_identity=True
        with patch.object(f,'validate_envelope'),self.assertRaises(ValueError):f.run_fixture(self.root,f.SOURCE,f.RESTORE,'unused',self.backend,fake_decrypt)
        self.assertEqual(self.backend.restores,[])

    def test_failed_postcheck_returns_no_receipt(self):
        self.backend.bad_post=True
        with patch.object(f,'validate_envelope'),patch.object(f,'encrypt_archive',side_effect=fake_encrypt),self.assertRaises(ValueError):
            f.run_fixture(self.root,f.SOURCE,f.RESTORE,'unused',self.backend,fake_decrypt)

    def test_missing_crypto_pins_reject_before_any_database_query(self):
        with self.assertRaises(ValueError):f.run_fixture(self.root,f.SOURCE,f.RESTORE,'unused',self.backend,fake_decrypt)
        self.assertEqual(self.backend.sql_calls,0)
        self.assertEqual(self.backend.restores,[])

    def test_mismatched_recovered_bytes_never_reach_restore(self):
        with patch.object(f,'validate_envelope'),patch.object(f,'encrypt_archive',side_effect=fake_encrypt),self.assertRaises(ValueError):
            f.run_fixture(self.root,f.SOURCE,f.RESTORE,'unused',self.backend,lambda data,database:b'wrong')
        self.assertEqual(self.backend.restores,[])


if __name__=='__main__':unittest.main()

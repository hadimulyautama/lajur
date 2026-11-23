"""Psycopg 3 interface regression; no live database or network."""
import hashlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import psycopg
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hosted_profile import identity_target

class IdentityTLSInterfaceTests(unittest.TestCase):
    def test_psycopg_336_exposes_tls_on_pgconn_only(self):
        self.assertEqual(psycopg.__version__, '3.3.6')
        self.assertFalse(hasattr(psycopg.ConnectionInfo, 'ssl_in_use'))
        self.assertTrue(hasattr(psycopg.pq.PGconn, 'ssl_in_use'))

    def test_postgres_name_array_decodes_to_expected_schema_list(self):
        # current_schemas(false) returns PostgreSQL name[] (OID 1003).
        from psycopg.adapt import Transformer
        from psycopg.pq import Format
        loader=Transformer().get_loader(1003, Format.TEXT)
        value=loader.load(b'{lajur_identity,pg_catalog}')
        self.assertEqual(value,['lajur_identity','pg_catalog'])
        self.assertIs(type(value),list)
        self.assertTrue(all(type(part) is str for part in value))
        self.assertNotEqual(loader.load(b'{pg_catalog,lajur_identity}'),value)

    def test_tls_and_missing_transport_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            ca=Path(directory)/'ca.pem'
            ca.write_bytes(b'synthetic-public-ca')
            ca.chmod(0o600)
            target=SimpleNamespace(host='fixture.railway.internal',port=5432,database='fixture',ca_sha256=hashlib.sha256(ca.read_bytes()).hexdigest())
            registry=SimpleNamespace(target=target,identity_role='fixture_identity')
            options={'sslmode':'verify-full','sslrootcert':str(ca),'options':'-c search_path=lajur_identity,pg_catalog'}
            settings={'ENGINE':'django.db.backends.postgresql','HOST':target.host,'PORT':'5432','NAME':target.database,'USER':registry.identity_role,'OPTIONS':options}
            for ssl in (True, False, None):
                with self.subTest(ssl=ssl):
                    pgconn=Mock(spec_set=psycopg.pq.PGconn)
                    pgconn.ssl_in_use=ssl
                    raw=SimpleNamespace(pgconn=pgconn,info=psycopg.ConnectionInfo(pgconn))
                    cursor=Mock()
                    cursor.fetchone.return_value=('fixture','fixture_identity','fixture_identity',['lajur_identity','pg_catalog'],False,False,False,False)
                    wrapped=Mock()
                    wrapped.settings_dict=settings
                    wrapped.connection=raw
                    wrapped.cursor.return_value.__enter__=Mock(return_value=cursor)
                    wrapped.cursor.return_value.__exit__=Mock(return_value=False)
                    with patch.object(identity_target,'connections',{'default':wrapped}):
                        if ssl is True:
                            identity_target.verify_identity_registry(registry)
                            cursor.execute.assert_called_once()
                        else:
                            with self.assertRaises(ValueError): identity_target.verify_identity_registry(registry)
                            wrapped.cursor.assert_not_called()
            wrapped=Mock(); wrapped.settings_dict=settings; wrapped.connection=None
            with patch.object(identity_target,'connections',{'default':wrapped}):
                with self.assertRaises(ValueError): identity_target.verify_identity_registry(registry)
                wrapped.cursor.assert_not_called()

if __name__=='__main__': unittest.main()

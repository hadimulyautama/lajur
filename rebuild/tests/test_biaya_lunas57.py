"""Pure/source contract tests for57. No PostgreSQL connection or CI invocation."""
import ast
from contextlib import contextmanager
import hashlib
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import biaya_lunas57_startup as frozen,biaya_lunas57_gate as gate
from app import biaya_berulang58_startup as successor

BASE_QUERY="SELECT 'baseline56'"
BASE_CHECKS=[(BASE_QUERY,None,'ok56')]


class Cursor:
    def __init__(self,value):
        self.value=value
    def fetchone(self):
        return self.value


class Connection:
    def __init__(self,values):
        # Legacy56/57 fixture: only the two known58 discovery queries are
        # explicitly absent. Every other unmodelled query must still fail.
        self.values={successor.FOOTPRINT:(False,),
                     successor.STARTUP_FOOTPRINT:(False,),**values}
        self.calls=[]
    def execute(self,query,params=None):
        self.calls.append((query,params))
        if query not in self.values:
            raise AssertionError('Unexpected query: '+query[:80])
        return Cursor(self.values[query])


class AsyncCursor(Cursor):
    async def fetchone(self):
        return self.value


class AsyncConnection(Connection):
    async def execute(self,query,params=None):
        self.calls.append((query,params))
        if query not in self.values:
            raise AssertionError('Unexpected query: '+query[:80])
        return AsyncCursor(self.values[query])


def complete_values():
    return {
        frozen.FOOTPRINT:(True,),frozen.STARTUP_FOOTPRINT:(True,),
        frozen.MARKER_SQL:(frozen.MIGRATION_SHA,),
        BASE_QUERY:('ok56',),frozen.CATALOG:('a'*64,),
        frozen.REGISTRY:(frozen.MIGRATION_SHA,)}


@contextmanager
def reviewed():
    with patch.object(frozen,'EXPECTED','a'*64), \
         patch.object(frozen.prior,'pinned',return_value=True), \
         patch.object(frozen.prior,'checks',return_value=BASE_CHECKS), \
         patch.object(frozen.prior,'ready',side_effect=AssertionError('Recursive prior.ready called')), \
         patch.object(frozen.prior,'async_ready',side_effect=AssertionError('Recursive prior.async_ready called')):
        yield


class SourceContract(unittest.TestCase):
    def test_sql57_hash_and_reviewed_pin_with_explicit_unreviewed_case(self):
        path=ROOT/'migrations/0057_biaya_lunas.sql'
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),frozen.MIGRATION_SHA)
        self.assertEqual(frozen.EXPECTED,
                         '08e680973493e6aa398750c347d424614cba5840190f45be66241d0c3e759755')
        with patch.object(frozen.prior,'pinned',return_value=True):
            self.assertTrue(gate.pinned())
            with patch.object(frozen,'EXPECTED','0'*64):
                self.assertFalse(gate.pinned())

    def test_only_the_approved_guard_is_removed(self):
        old_path=ROOT/'migrations/0017_koreksi_biaya_langsung.sql'
        self.assertEqual(hashlib.sha256(old_path.read_bytes()).hexdigest(),
                         'b698ff14e7d3aed183894637ee6e40d3b5d69efd3c53c3c1ef358711189da319')
        old_source=old_path.read_text()
        old_body=re.search(r'CREATE OR REPLACE FUNCTION lajur\.ubah_dokumen_biaya\(.*?AS \$\$(.*?)\$\$;',old_source,re.S)[1]
        sql=(ROOT/'migrations/0057_biaya_lunas.sql').read_text()
        anchor=re.search(r'anchor text:=\$guard57\$(.*?)\$guard57\$;',sql,re.S)[1]
        self.assertEqual(anchor,''.join(old_source.splitlines(keepends=True)[104:111]))
        self.assertEqual(old_body.count(anchor),1)
        new_body=old_body.replace(anchor,'')
        self.assertEqual(hashlib.sha256(old_body.encode()).hexdigest(),frozen.OLD_BODY_SHA)
        self.assertEqual(hashlib.sha256(new_body.encode()).hexdigest(),frozen.NEW_BODY_SHA)
        for preserved in ('cash_only:=EXISTS',
                          'Ubah memerlukan sedikitnya satu item terutang',
                          'Pertahankan sedikitnya satu item terutang',
                          'PERFORM lajur.cek_koreksi_biaya_langsung(p_asal,target);',
                          'PERFORM lajur.cek_kas_koreksi_dokumen_biaya(p_asal,target);',
                          'n.jumlah>=lajur.puncak_bayar_biaya(a.jangkar_dokumen_id,a.jangkar_urutan)',
                          'PERFORM lajur.kunci_akar_biaya',
                          'Periode tanggal asal tidak terbuka',
                          'RETURN lajur.hasil_koreksi_dokumen_biaya'):
            self.assertEqual(new_body.count(preserved),old_body.count(preserved))
            self.assertGreater(new_body.count(preserved),0)

    def test_no_financial_grant_or_row_rewrite(self):
        sql=(ROOT/'migrations/0057_biaya_lunas.sql').read_text()
        grants=re.findall(r'GRANT EXECUTE ON FUNCTION (.*?)TO (.*?);',sql,re.S)
        self.assertEqual(grants,[('lajur.registri_biaya_lunas57()',
                                 'lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b')])
        self.assertNotRegex(sql,r'\b(?:CREATE|ALTER|DROP) TABLE\b')
        self.assertNotRegex(sql,r'\b(?:INSERT INTO|UPDATE|DELETE FROM) lajur\.')
        self.assertIn("to_jsonb(p)-'prosrc'",sql)
        self.assertIn('after_attrs IS DISTINCT FROM before_attrs',sql)

    def test_application_discovery_never_reads_private_registry(self):
        self.assertNotIn('migrasi_modul',frozen.FOOTPRINT)
        self.assertIn('migrasi_modul',frozen.STARTUP_FOOTPRINT)
        self.assertIn('md5(p.prosrc)',frozen.CATALOG)
        self.assertIn('a.is_grantable',frozen.CATALOG)
        tree=ast.parse((ROOT/'app/biaya_lunas57_startup.py').read_text())
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)
                and n.name=='catalogue_checks')
        recursive=[n for n in ast.walk(fn)if isinstance(n,ast.Call)
                   and isinstance(n.func,ast.Attribute)
                   and isinstance(n.func.value,ast.Name)
                   and n.func.value.id=='prior'
                   and n.func.attr in('ready','async_ready')]
        self.assertEqual(recursive,[])


class Readiness(unittest.TestCase):
    def test_schema56_is_not_capability57(self):
        conn=Connection({frozen.FOOTPRINT:(False,)})
        with reviewed():
            self.assertFalse(gate.ready(conn))
        self.assertEqual(conn.calls,[(successor.FOOTPRINT,None),(frozen.FOOTPRINT,None)])

    def test_complete57_uses_prior_checks_without_recursion(self):
        conn=Connection(complete_values())
        with reviewed():
            self.assertTrue(gate.ready(conn))
        self.assertIn((BASE_QUERY,None),conn.calls)

    def test_missing_wrong_marker_or_catalogue_fails_closed(self):
        for query,value in ((frozen.REGISTRY,(None,)),
                            (frozen.REGISTRY,('b'*64,)),
                            (frozen.CATALOG,('b'*64,)),
                            (BASE_QUERY,('wrong56',))):
            with self.subTest(query=query[:35],value=value):
                values=complete_values();values[query]=value
                with reviewed():
                    self.assertFalse(gate.ready(Connection(values)))

    def test_startup_returns_none_on_untouched56(self):
        conn=Connection({frozen.STARTUP_FOOTPRINT:(False,)})
        self.assertIsNone(gate.expected_system_catalogue(conn))

    def test_marker_only_partial_install_is_rejected(self):
        values=complete_values();values[frozen.FOOTPRINT]=(False,)
        values[frozen.CATALOG]=(None,)
        with reviewed(),self.assertRaises(ValueError):
            frozen.expected_system_catalogue(Connection(values))

    def test_startup_wrong_marker_rejected_before_catalogue(self):
        values=complete_values();values[frozen.MARKER_SQL]=(None,)
        conn=Connection(values)
        with reviewed(),self.assertRaises(ValueError):
            frozen.expected_system_catalogue(conn)
        self.assertNotIn((BASE_QUERY,None),conn.calls)

    def test_startup_preserves_existing_system_catalogue(self):
        with reviewed():
            self.assertEqual(gate.expected_system_catalogue(Connection(complete_values())),
                             frozen.prior_frozen.SYSTEM_AFTER)

    def test_unreviewed_pin_rejects_partial_install(self):
        conn=Connection({frozen.STARTUP_FOOTPRINT:(True,),
                         frozen.MARKER_SQL:(frozen.MIGRATION_SHA,)})
        with patch.object(frozen.prior,'pinned',return_value=True), \
             patch.object(frozen,'EXPECTED','0'*64),self.assertRaises(ValueError):
            frozen.expected_system_catalogue(conn)


class AsyncReadiness(unittest.IsolatedAsyncioTestCase):
    async def test_complete_and_wrong_registry(self):
        with reviewed():
            self.assertTrue(await gate.async_ready(AsyncConnection(complete_values())))
            values=complete_values();values[frozen.REGISTRY]=(None,)
            self.assertFalse(await gate.async_ready(AsyncConnection(values)))

    async def test_absent57(self):
        with reviewed():
            self.assertFalse(await gate.async_ready(AsyncConnection({frozen.FOOTPRINT:(False,)})))


if __name__=='__main__':
    unittest.main()

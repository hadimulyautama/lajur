"""Source-contract delta only; synthetic rows, not PostgreSQL/System41 proof."""
import asyncio
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pajak_pasangan_startup as pair,financial_startup74 as financial,next110_startup as next110
from app import aset_gate62 as asset,rekonsiliasi_bank_gate as bank
from app import lot_startup72 as lot,payment_correction_startup73 as correction
from app import role_login_gate as login

QUERY='SELECT '+login.TOKEN

class Row:
    def __init__(self,value):self.value=value
    def fetchone(self):return self.value
class Connection:
    def __init__(self,overrides=None):
        self.rows={q:(e,)for q,_,e in pair.catalogue_checks()}
        self.rows.update({next110.FOOTPRINT:(False,),pair.FOOTPRINT:(True,),financial.FOOTPRINT:(True,),asset.FOOTPRINT:(True,),
                          bank.FOOTPRINT:(True,),bank.STARTUP_FOOTPRINT:(True,),correction.FOOTPRINT:(True,),
                          login.REGISTRY_EXISTS:(True,),login.REGISTRY:(login.contract.MIGRATION_SHA,),
                          QUERY.replace(login.TOKEN,login.STRICT):(True,True,False),
                          QUERY.replace(login.TOKEN,login.COMPANY):(True,True,True)})
        self.rows.update(overrides or {});self.calls=[]
    def execute(self,q,p=None):
        self.calls.append(q)
        if q not in self.rows:raise AssertionError('Unexpected query: '+q[:90])
        return Row(self.rows[q])
class AsyncRow:
    def __init__(self,row):self.row=row
    async def fetchone(self):return self.row.fetchone()
class AsyncConnection(Connection):
    async def execute(self,q,p=None):return AsyncRow(super().execute(q,p))

class PairSeal(unittest.TestCase):
    def setUp(self):
        # The test environment is wholly synthetic. This does not enable a host.
        env={k:v for k,v in os.environ.items()if not k.startswith('RAILWAY_')}
        env['LAJUR_PPN_PASANGAN_FIXTURE']='1'
        self.env=patch.dict(os.environ,env,clear=True);self.env.start();self.addCleanup(self.env.stop)
    def test_source_pins_and_system_query_are_exact(self):
        self.assertTrue(pair.pinned())
        self.assertEqual(len(list(pair.catalogue_checks())),71)
        self.assertEqual(pair.BEFORE[pair.SYSTEM_QUERY_SHA],financial.SYSTEM_AFTER)
        self.assertNotEqual(pair.SYSTEM_AFTER,financial.SYSTEM_AFTER)
        self.assertIn((pair.system.CATALOG,None,pair.SYSTEM_AFTER),list(pair.catalogue_checks()))
    def test_all_startup_getters_use_verified_successor(self):
        for getter in (pair.expected_system_catalogue,financial.expected_system_catalogue,
                       asset.system_catalogue,bank.system_catalogue,bank.expected_system_catalogue,
                       correction.expected_system_catalogue,lot.expected_system_catalogue):
            with self.subTest(getter=getter.__module__):
                c=Connection();self.assertEqual(getter(c),pair.SYSTEM_AFTER)
                self.assertIn(pair.CATALOG,c.calls);self.assertIn(pair.REGISTRY,c.calls)
    def test_each_check_drift_blocks_sync_and_async(self):
        for q,_,expected in pair.catalogue_checks():
            with self.subTest(query=q[:45]):
                c=Connection({q:('tampered',)})
                self.assertFalse(pair.ready(c))
                with self.assertRaises(ValueError):financial.expected_system_catalogue(c)
                self.assertFalse(asyncio.run(pair.async_ready(AsyncConnection({q:('tampered',)}))))
    def test_async_worker_entry_verifies_same_contract(self):
        self.assertTrue(asyncio.run(asset.async_ready(AsyncConnection())))
        self.assertTrue(asyncio.run(financial.async_ready(AsyncConnection())))
    def test_partial_successor_is_not_treated_as_legacy(self):
        c=Connection({pair.CATALOG:(None,)})
        with self.assertRaises(ValueError):asset.system_catalogue(c)
        with self.assertRaises(ValueError):bank.expected_system_catalogue(c)
    def test_host_or_disabled_fixture_cannot_return_successor_seal(self):
        for env in ({'RAILWAY_ENVIRONMENT_ID':'synthetic-denial-test'}, {'LAJUR_PPN_PASANGAN_FIXTURE':'0'}):
            with patch.object(pair,'RELEASE_SEALED',False),patch.dict(os.environ,env):
                c=Connection()
                with self.assertRaises(ValueError):pair.expected_system_catalogue(c)
                self.assertEqual(c.calls,[])
    def test_wrong_boolean_shape_not_accepted(self):
        for row in ((1,),('true',),None,(True,False)):
            with self.subTest(row=row),self.assertRaises(ValueError):pair.present(Connection({pair.FOOTPRINT:row}))
        self.assertFalse(pair.ready(Connection({pair.REGISTRY:(1,)})))
        self.assertFalse(asyncio.run(pair.async_ready(AsyncConnection({pair.REGISTRY:(1,)}))))
    def test_old74_without_pair_keeps_legacy_fingerprint(self):
        c=Connection({pair.FOOTPRINT:(False,)})
        # Validate the existing old ready contract separately from this additive unit fixture.
        with patch.object(financial,'ready',return_value=True)as ready:
            self.assertEqual(financial.expected_system_catalogue(c),financial.SYSTEM_AFTER)
            ready.assert_called_once_with(c)
    def test_login_bridge_uses_same_seal_without_changing_login_predicate(self):
        c=Connection();self.assertEqual(login.catalog_row(c,QUERY),(True,True,True))
        self.assertEqual(c.calls[0],QUERY.replace(login.TOKEN,login.STRICT))
        self.assertEqual(c.calls[-1],QUERY.replace(login.TOKEN,login.COMPANY))
    def test_drift_does_not_reach_login_compatibility_read(self):
        c=Connection({pair.system.CATALOG:('wrong-system',)})
        self.assertEqual(login.catalog_row(c,QUERY),(True,True,False))
        self.assertNotIn(QUERY.replace(login.TOKEN,login.COMPANY),c.calls)
    def test_source_tamper_blocks_pinned_contract(self):
        # A process that starts from tampered files has proven nothing yet.
        pair.pinned.forget()
        with patch.object(pair,'SYSTEM_AFTER',financial.SYSTEM_AFTER):self.assertFalse(pair.pinned())
        with patch.object(pair,'SYSTEM_QUERY_SHA','0'*64):self.assertFalse(pair.pinned())
    def test_public_getter_has_no_direct_registry_or_write_queries(self):
        c=Connection();bank.system_catalogue(c)
        self.assertTrue(all(q.lstrip().upper().startswith(('SELECT','WITH'))for q in c.calls))
        self.assertFalse(any('FROM lajur.migrasi_modul' in q for q in c.calls))

if __name__=='__main__':unittest.main()

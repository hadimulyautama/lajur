"""Release safety at the reader60 -> bank61 boundary; no SQL or roles mutated."""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import rekonsiliasi_bank_gate as bank,pembelian_ppn60_gate as prior,role_login_gate as login
from app import aset_gate62 as asset

class Connection:
    def __init__(self,public=False,marker=False):self.public=public;self.marker=marker;self.calls=[]
    def execute(self,q,p=None):
        self.calls.append((q,p))
        if q==bank.FOOTPRINT:return SimpleNamespace(fetchone=lambda:(self.public,))
        if q==bank.STARTUP_FOOTPRINT:return SimpleNamespace(fetchone=lambda:(self.public or self.marker,))
        if q==asset.FOOTPRINT:return SimpleNamespace(fetchone=lambda:(False,))
        raise AssertionError('Unexpected SQL: '+q[:80])

class AsyncConnection:
    def __init__(self,present):self.present=present;self.calls=[]
    async def execute(self,q,p=None):
        self.calls.append((q,p))
        if q==asset.FOOTPRINT:return SimpleNamespace(fetchone=AsyncMock(return_value=(False,)))
        if q!=bank.FOOTPRINT:raise AssertionError('Unexpected SQL')
        return SimpleNamespace(fetchone=AsyncMock(return_value=(self.present,)))

def contract(*,pinned=True,ready=True):
    return SimpleNamespace(pinned=Mock(return_value=pinned),ready=Mock(return_value=ready),async_ready=AsyncMock(return_value=ready),SYSTEM_AFTER='a'*64)

class ReaderBoundary(unittest.TestCase):
    def test_old_schema_and_flag0_preserve_purchase_reader(self):
        c=Connection()
        with patch.dict(os.environ,{bank.FLAG:'0'}),patch.object(prior.frozen,'ready',return_value=True)as old,patch.object(bank,'_contract')as successor:
            self.assertTrue(prior.ready(c));old.assert_called_once_with(c);successor.assert_not_called()
    def test_requested_feature_on_old_schema_is_not_ready(self):
        with patch.dict(os.environ,{bank.FLAG:'1'}),patch.object(prior.frozen,'ready')as old:
            self.assertFalse(prior.ready(Connection()));old.assert_not_called()
    def test_partial_install_does_not_fall_back_even_with_flag0(self):
        with patch.dict(os.environ,{bank.FLAG:'0'}),patch.object(bank,'_contract',return_value=None),patch.object(prior.frozen,'ready')as old:
            self.assertFalse(prior.ready(Connection(public=True)));old.assert_not_called()
    def test_read_after_install_survives_all_write_flags_off(self):
        frozen=contract()
        with patch.dict(os.environ,{bank.FLAG:'0','LAJUR_POSTING_ENABLED':'0'}),patch.object(bank,'_contract',return_value=frozen),patch.object(prior.frozen,'ready')as old:
            self.assertTrue(prior.ready(Connection(public=True)));self.assertFalse(bank.writable());old.assert_not_called()
    def test_unpinned_or_wrong_successor_never_accepts_legacy(self):
        for pinned,ready in ((False,True),(True,False)):
            with self.subTest(pinned=pinned,ready=ready),patch.object(bank,'_contract',return_value=contract(pinned=pinned,ready=ready)),patch.object(prior.frozen,'ready')as old:
                self.assertFalse(prior.ready(Connection(public=True)));old.assert_not_called()
    def test_lone_marker_is_rejected_by_admin_startup(self):
        with patch.object(bank,'_contract',return_value=None):
            with self.assertRaises(ValueError):bank.expected_system_catalogue(Connection(marker=True))
    def test_admin_absence_preserves_old_startup(self):
        self.assertIsNone(bank.expected_system_catalogue(Connection()))
    def test_public_probe_never_reads_private_registry(self):
        self.assertNotIn('lajur.migrasi_modul',bank.FOOTPRINT)
        self.assertIn('lajur.migrasi_modul',bank.STARTUP_FOOTPRINT)
    def test_only_both_write_flags_enable_mutation(self):
        for feature,posting,result in (('0','0',False),('0','1',False),('1','0',False),('1','1',True)):
            with patch.dict(os.environ,{bank.FLAG:feature,'LAJUR_POSTING_ENABLED':posting}):self.assertEqual(bank.writable(),result)

class AsyncReaderBoundary(unittest.IsolatedAsyncioTestCase):
    async def test_absent_schema_flag0_or_flag1(self):
        for enabled in ('0','1'):
            with patch.dict(os.environ,{bank.FLAG:enabled}),patch.object(prior.frozen,'async_ready',new=AsyncMock(return_value=True))as old:
                self.assertEqual(await prior.async_ready(AsyncConnection(False)),enabled=='0')
                self.assertEqual(old.await_count,1 if enabled=='0'else 0)
    async def test_partial_flag0_blocks_and_valid_flag0_reads(self):
        for frozen,expected in ((None,False),(contract(),True)):
            with patch.dict(os.environ,{bank.FLAG:'0'}),patch.object(bank,'_contract',return_value=frozen),patch.object(prior.frozen,'async_ready',new=AsyncMock())as old:
                self.assertEqual(await prior.async_ready(AsyncConnection(True)),expected);old.assert_not_awaited()

class LoginBoundary(unittest.TestCase):
    query="SELECT owner_safe, writer_safe, bool_and(__LOGIN_REQUIREMENT__ AND privilege_safe) FROM roles r"
    def connection(self,*,catalogue='a'*64):
        calls=[]
        def execute(q,p=()):
            calls.append((q,p))
            if q==self.query.replace(login.TOKEN,login.STRICT):answer=(True,True,False)
            elif q==login.REGISTRY_EXISTS:answer=(True,)
            elif q==bank.FOOTPRINT:answer=(True,)
            elif q==login.contract.CATALOG:answer=(catalogue,)
            elif q==login.REGISTRY:answer=(login.contract.MIGRATION_SHA,)
            elif q==self.query.replace(login.TOKEN,login.COMPANY):answer=(True,True,True)
            else:raise AssertionError(q[:100])
            return SimpleNamespace(fetchone=lambda:answer)
        return SimpleNamespace(execute=execute),calls
    def test_disabled_human_requires_exact_successor_system_and_original_predicates(self):
        c,calls=self.connection()
        with patch.object(bank,'system_catalogue',return_value='a'*64):self.assertEqual(login.catalog_row(c,self.query),(True,True,True))
        self.assertEqual(calls[-1][0],self.query.replace(login.TOKEN,login.COMPANY));self.assertIn('privilege_safe',calls[-1][0])
    def test_wrong_system_or_unready_successor_does_not_relax_login(self):
        for mismatch in ('catalogue','successor'):
            c,calls=self.connection(catalogue='b'*64 if mismatch=='catalogue'else'a'*64)
            with patch.object(bank,'system_catalogue',return_value='a'*64,side_effect=ValueError('not ready')if mismatch=='successor'else None):self.assertEqual(login.catalog_row(c,self.query),(True,True,False))
            self.assertNotIn(self.query.replace(login.TOKEN,login.COMPANY),[q for q,p in calls])

if __name__=='__main__':unittest.main()

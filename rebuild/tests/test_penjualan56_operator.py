"""Focused safety contracts for the47..56 renderer/operator; no database."""
import copy,hashlib,json,sys,time,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import migrasi_penjualan_utuh as render
import penjualan_utuh_maintenance as operator
from app import penjualan47_gate,penjualan47_startup


def snapshots():
    empty=dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')
    old={('table'+str(i)):dict(empty)for i in range(112)}
    old.update(versi_pengiriman46=dict(count=2,sha256='legacy-shipping',order='PK'),migrasi_modul=dict(count=43,sha256='before',order='PK'))
    before=dict(tables=old,sequences={'a':1,'b':2,'c':3},database_locale=['UTF8'],data_hash_algorithm='exact',definitions=[['old']],acl=[['oldacl']])
    after=copy.deepcopy(before);after['tables']['migrasi_modul'].update(count=53,sha256='after')
    after['tables']['versi_pengiriman46']['sha256']='new-json-with-null-column'
    after['tables'].update({n:dict(empty)for n in operator.NEW_TABLES})
    after['sequences']['peristiwa_penjualan47_ordinal_seq']=[1,False]
    after['definitions'].append(['new']);after['acl'].append(['entry56'])
    return before,after,copy.deepcopy(before['tables']['versi_pengiriman46'])


class OperatorSafety(unittest.TestCase):
    def test_unreviewed_render_and_operator_stay_closed(self):
        with patch.object(operator,'SQL_RENDER_SHA','0'*64):
            self.assertFalse(operator.pinned())
            with self.assertRaises(operator.core.MaintenanceStopped):
                operator.run({},b'')
        with patch.object(penjualan47_gate,'pinned',return_value=False):
            with self.assertRaisesRegex(ValueError,'unreviewed'):
                render.migration()

    def test_reviewed_render_is_one_transaction_exact_source_and_two_final_entries(self):
        checks=[('SELECT 1',None,'before')]
        successor=[('SELECT 2',None,{'kind':'metadata','data':{'quote':"a'b"}})]
        with patch.object(penjualan47_gate,'pinned',return_value=True),patch.object(render,'core_guard',return_value='BEGIN;\n'),patch.object(render,'condition',return_value='false'),patch.object(render,'ROOT',ROOT),patch('app.pengiriman_gate.checks',return_value=checks),patch.object(penjualan47_gate,'checks',return_value=successor):
            text=render.migration()
        self.assertTrue(text.startswith('BEGIN;'))
        self.assertEqual(text.count('COMMIT;'),1)
        self.assertEqual(text.count('INSERT INTO lajur.migrasi_modul VALUES('),10)
        self.assertIn("a''b",text)
        self.assertLess(text.index('DO $prior$'),text.index('CREATE TABLE lajur.nomor_penjualan47'))
        for acl in render.APPROVED_ENTRY_ACL:
            self.assertEqual(text.count(acl),1)
            self.assertGreater(text.index(acl),text.index('CREATE FUNCTION lajur.kontrak_penjualan56'))
            self.assertLess(text.index(acl),text.index('DO $after$'))
        self.assertNotIn('GRANT EXECUTE ON FUNCTION lajur.simpan_tagihan47',text)

    def test_changed_source_pin_prevents_render(self):
        with patch.object(penjualan47_gate,'pinned',return_value=True),patch.dict(penjualan47_startup.MIGRATION_PINS,{'0048_tagihan_barang':'f'*64}):
            with self.assertRaisesRegex(ValueError,'differs'):
                render.migration()

    def test_transition_accepts_only_reviewed_nullable_shipping_projection(self):
        before,after,projection=snapshots()
        delta=operator.transition(before,after,projection,allow_golden=True)
        self.assertEqual(delta['acl']['added'],[['entry56']])
        self.assertEqual(operator.transition(before,after,projection,delta),delta)
        projection['sha256']='tampered'
        with self.assertRaisesRegex(operator.core.MaintenanceStopped,'versi_pengiriman46'):
            operator.transition(before,after,projection,delta)

    def test_legacy_rows_new_table_facts_sequences_and_metadata_cannot_drift(self):
        for kind in('legacy','newfacts','sequence','newsequence','acl'):
            before,after,projection=snapshots();delta=operator.transition(before,after,projection,allow_golden=True)
            if kind=='legacy':after['tables']['table0']['sha256']='changed'
            elif kind=='newfacts':after['tables'][sorted(operator.NEW_TABLES)[0]]['count']=1
            elif kind=='sequence':after['sequences']['a']=2
            elif kind=='newsequence':after['sequences']['peristiwa_penjualan47_ordinal_seq']=[2,True]
            else:after['acl'].append(['public'])
            with self.subTest(kind=kind),self.assertRaises(operator.core.MaintenanceStopped):
                operator.transition(before,after,projection,delta)

    def test_golden_transition_never_implicitly_permitted(self):
        before,after,projection=snapshots()
        with self.assertRaisesRegex(operator.core.MaintenanceStopped,'Reviewed metadata'):
            operator.transition(before,after,projection)
        with self.assertRaisesRegex(ValueError,'caller'):
            render._condition('SELECT %s',('x',),{})

    def test_metadata_golden_roundtrip_has_same_exact_shape(self):
        before,after,projection=snapshots()
        before['definitions']=[('function','old',{'acl':['A']})]
        after['definitions']=before['definitions']+[('function','new',{'acl':['B']})]
        golden=operator.transition(before,after,projection,allow_golden=True)
        self.assertEqual(operator.transition(before,after,projection,json.loads(json.dumps(golden))),golden)

    def test_maintenance_reuses_exact_core_and_no_direct_apply_cli(self):
        self.assertEqual(hashlib.sha256((ROOT/'tools/maintenance_core.py').read_bytes()).hexdigest(),operator.CORE_SHA)
        source=Path(render.__file__).read_text()
        self.assertNotIn("add_argument('--apply'",source)
        self.assertIn('budget_seconds=90',Path(operator.__file__).read_text())
        self.assertIn('ORDER BY perusahaan_id,akar_id,revisi',Path(operator.__file__).read_text())

if __name__=='__main__':unittest.main()

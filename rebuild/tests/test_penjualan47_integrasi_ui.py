"""Real mounted route ordering and safe UI links; no database/startup or grants."""
import sys
from pathlib import Path
import unittest
from unittest.mock import MagicMock,patch
from types import SimpleNamespace
from datetime import date
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from starlette.routing import Match
from app import main,tagihan47_web as invoices,penjualan47_gate as gate,penjualan47_startup as frozen
from app import tagihan47_read as reads

ID='10000000-0000-0000-0000-000000000001'
ITEM='20000000-0000-0000-0000-000000000001'

class MountedSalesRoutes(unittest.TestCase):
    def resolve(self,path,method='GET'):
        for route in main.app.routes:
            match,_=route.matches(dict(type='http',path=path,method=method,root_path=''))
            if match==Match.FULL:return route.endpoint.__module__
        self.fail('No route: '+path)
    def test_invoice_edit_is_not_captured_as_settlement_slug(self):
        self.assertEqual(self.resolve('/penjualan/barang/'+ID+'/ubah'),'app.tagihan47_web')
        self.assertEqual(self.resolve('/penjualan/barang/'+ID),'app.tagihan47_web')
        self.assertEqual(self.resolve('/penjualan/barang/status/'+ID),'app.tagihan47_web')
    def test_settlements_and_dp_precede_legacy_matching_routes(self):
        for path in ('/penjualan/barang/'+ID+'/retur/baru','/penjualan/barang/retur/'+ID+'/ubah',
                     '/penjualan/barang/retur/'+ID+'/refund/baru','/penjualan/pemesanan/'+ID+'/dp/baru',
                     '/penjualan/pemesanan/'+ID+'/dp/'+ID):
            with self.subTest(path=path):self.assertEqual(self.resolve(path),'app.tagihan47_aksi_web')
    def test_unpinned_gate_stays_closed_even_when_flag_set(self):
        conn=MagicMock()
        with patch.dict('os.environ',{gate.FLAG:'1'}),patch.object(frozen,'EXPECTED','0'*64):
            self.assertTrue(gate.configured());self.assertFalse(gate.ready(conn));conn.execute.assert_not_called()

class InvoiceActionLinks(unittest.TestCase):
    def test_paid_invoice_still_allows_real_return_without_new_receipt(self):
        conn=MagicMock()
        def execute(sql,args):
            if 'permintaan_penjualan56' in sql:
                self.assertEqual(args[0],'sumber_retur_tagihan53')
                return SimpleNamespace(fetchone=lambda:({'kind':'rows','data':[dict(jumlah_tersisa='1')]},))
            if 'count(*)=1' in sql:return SimpleNamespace(fetchone=lambda:(True,))
            return SimpleNamespace(fetchone=lambda:(False,))
        conn.execute.side_effect=execute
        record=dict(id=ID,aksi='buat',editor_isian={},tanggal=date(2026,12,6),sasaran_id=ID,revisi=1,sisa_minor=0,kredit_minor=0)
        with patch.object(invoices.dispatch,'preview_delete_invoice'):
            value=invoices._actions(conn,record)
        self.assertTrue(value['can_return']);self.assertFalse(value['can_receive'])
        self.assertEqual(value['actions']['return'],'/penjualan/barang/'+ID+'/retur/baru')
    def test_current_history_opens_editable_detail_old_version_readonly(self):
        conn=MagicMock();conn.execute.return_value.fetchall.return_value=[
            (UUID(ID),UUID(ITEM),'TPB-1','penerimaan',2,'ubah',date(2026,12,6),None,200,True),
            (UUID(ID),UUID(ITEM),'TPB-1','penerimaan',1,'buat',date(2026,12,6),None,300,False)]
        values=reads.history(conn,dict(sasaran_id=ID))
        self.assertEqual(values[0]['url'],'/penjualan/barang/penerimaan/'+ID)
        self.assertEqual(values[1]['url'],'/penjualan/barang/penerimaan/'+ID+'?versi=1')
        self.assertTrue(values[0]['efektif']);self.assertFalse(values[1]['efektif'])

if __name__=='__main__':unittest.main()

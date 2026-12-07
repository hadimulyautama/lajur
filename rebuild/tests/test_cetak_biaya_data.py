"""Complete print projection: snapshot tax, original anchors and no list pagination."""
import sys
import unittest
from pathlib import Path
from datetime import date
from unittest.mock import Mock, patch
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import dokumen_biaya_cetak as reader
from app import biaya_berulang58_gate as recurring
from app import dokumen_biaya_draf_web as page

ID,JOURNAL=UUID(int=101),UUID(int=102)


class CetakDataTests(unittest.TestCase):
    def data(self):
        row=('BY-2026-1',date(2026,12,7),'BUKTI',[],1,JOURNAL)
        tax=dict(tarif='11',pencatatan='masukan',referensi_bukti='FP-1')
        items=[(1,'Penerima A','Operasional','1111',10000000,1100000,11100000,'langsung',11100000,'5600',['angkut'],tax),
               (2,'Penerima B','Jasa','2110',20000000,2200000,22200000,'terutang',17100000,'5601',[],dict(tax,pencatatan='beban')),
               (3,'Penerima C','Biaya lain','2110',5000000,0,5000000,'terutang',4500000,'5601',[],None)]
        payments=[(UUID(int=200+n),2,date(2026,12,7),'1112',100000,None,None,None,ID,None) for n in range(15)]
        payments[0]=(*payments[0][:5],UUID(int=400),date(2026,12,7),'Salah rekening',ID,ID)
        return row,items,payments

    def read(self,*,meta=None,dues=None):
        row,items,payments=self.data()
        cursor=Mock();cursor.fetchall.return_value=dues if dues is not None else [(1,None,'1140'),(2,date(2026,12,31),None),(3,date(2026,12,31),None)]
        conn=Mock()
        def read_query(sql,params):
            out=Mock();out.fetchall.return_value=[] if 'jurnal_penghapusan_biaya' in sql else [(ID,'BY-2026-1',1)];return out
        conn.execute.side_effect=read_query
        with patch.object(reader.versions,'info',return_value=meta),patch.object(reader.partial,'execute',return_value=cursor),patch.object(reader,'labels',return_value={JOURNAL:'JBY-1'}),patch.object(recurring,'installed',return_value=False):
            return reader.document(conn,ID,row,items,payments)

    def test_frozen_tax_amounts_and_all_payments_preserved(self):
        doc=self.read()
        self.assertEqual(len(doc['payments']),15)
        self.assertEqual(doc['payments'][0]['pembalik_id'],UUID(int=400))
        self.assertEqual(doc['items'][0]['data_pajak']['tarif'],'11')
        self.assertEqual(sum(i['jumlah'] for i in doc['items']),38300000)
        self.assertEqual(sum(i['sisa'] for i in doc['items'] if i['mode_bayar']=='terutang'),21600000)
        self.assertEqual(doc['items'][1]['jatuh_tempo'],date(2026,12,31))
        self.assertEqual(doc['nomor_jurnal'],'JBY-1')
        self.assertEqual(doc['items'][0]['akun_pajak'],'1140')
        self.assertEqual(doc['payments'][0]['versi_saat_bayar'],'BY-2026-1 · versi 1')

    def test_version_keeps_logical_identity_and_deletion_receipt(self):
        receipt=(UUID(int=500),date(2026,12,7),'Tidak ada transaksi')
        meta=dict(nomor_akar='BY-AWAL',versi=2,pengganti=None,terbaru=ID,dihapus=receipt)
        doc=self.read(meta=meta)
        self.assertEqual((doc['nomor'],doc['nomor_fisik'],doc['versi']),('BY-AWAL','BY-2026-1',2))
        self.assertEqual(doc['dihapus'],receipt)

    def test_missing_deadline_projection_fails_closed(self):
        with self.assertRaisesRegex(ValueError,'belum lengkap'):self.read(dues=[(1,None,None)])

    def test_unposted_document_cannot_be_printed(self):
        row,items,payments=self.data()
        with self.assertRaisesRegex(ValueError,'terposting'):
            reader.document(Mock(),ID,(*row[:5],None),items,payments)

    def test_print_history_is_not_limited_by_screen_preferences(self):
        cursor=Mock();cursor.fetchall.return_value=self.data()[2]
        conn=Mock();conn.execute.return_value=cursor
        with patch.object(page.partial,'installed',return_value=True),patch.object(page.partial,'execute',return_value=cursor) as execute:
            history=page._riwayat_bayar(conn,ID,complete=True)
            sql,params=execute.call_args.args[1:]
        self.assertEqual(len(history),15)
        self.assertNotIn('LIMIT',sql)
        self.assertNotIn('OFFSET',sql)
        self.assertEqual(params,(ID,))
        self.assertIn('i.jangkar_dokumen_id',sql)

    def test_screen_history_remains_paged(self):
        cursor=Mock();cursor.fetchall.return_value=[]
        with patch.object(page.partial,'installed',return_value=True),patch.object(page.partial,'execute',return_value=cursor) as execute:
            page._riwayat_bayar(Mock(),ID)
            sql,params=execute.call_args.args[1:]
        self.assertIn('LIMIT',sql)
        self.assertIn('OFFSET',sql)
        self.assertEqual(len(params),2)


if __name__=='__main__':unittest.main()

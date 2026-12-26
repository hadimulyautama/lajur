"""Order pages: work date, parent list and last supplier price; no database."""
import unittest,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from datetime import date,datetime,timezone
from types import SimpleNamespace as N
from unittest.mock import patch
from app import tampilan_tanggal as dates,header_navigasi as header,pengadaan67 as domain
P='00000000-0000-4000-8000-00000000000'


class Orders(unittest.TestCase):
    def test_the_work_date_is_jakarta_even_before_seven(self):
        class Clock(datetime):
            @classmethod
            def now(cls,tz=None):return datetime(2026,12,25,22,30,tzinfo=timezone.utc).astimezone(tz)
        with patch.object(dates,'datetime',Clock):self.assertEqual(dates.hari_ini(),date(2026,12,26))

    def test_no_form_reads_the_server_day(self):
        for path in(ROOT/'app').glob('*_form*.py'):self.assertNotIn('date.today()',path.read_text(),path.name)

    def test_back_leads_to_the_list_of_the_document(self):
        detail='/pembelian/dokumen/'+P+'1'
        for path in(detail,'/pembelian/baru'):
            for stage in('penawaran','pemesanan'):
                with header.page_context(path,'tab='+stage):self.assertIn('href="/pembelian?tab='+stage+'"',header.page_header('Pembelian'))

    def test_latest_price_wins_and_an_expired_tax_is_not_suggested(self):
        order=(P+'2','karung','250000','belum_termasuk',P+'9','PB-1',date(2026,12,1),1);direct=(P+'2','kg','5100',None,None,'PB-2',date(2026,12,5),1)
        def run(*replies):
            queue=list(replies);return domain.last_terms(N(execute=lambda *_:N(fetchall=lambda:queue.pop(0))),P+'1',[P+'2'],'2026-12-26')[P+'2']
        got=run([order],[direct]);self.assertEqual((got['price'],got['unit'],got['mode'],got['date']),('5100','kg','','05-12-2026'))
        got=run([order],[],[]);self.assertEqual((got['price'],got['mode'],got['tax']),('250000','',None))
        self.assertEqual(domain.last_terms(None,'',[P+'2']),{})

    def test_a_received_order_offers_no_change_the_database_refuses(self):
        from uuid import uuid4
        from app import pengadaan67_ui as view
        from test_pengadaan67_ui import fixture,record
        values,_=fixture(kind='pesanan');order=record(values)
        order.update(status='disetujui',versions=[(1,'buat','disetujui','u1',datetime(2026,12,25,18,2,tzinfo=timezone.utc),{})],nama_pelaku={'u1':'staf@contoh.test'})
        page=view.detail(order)
        self.assertIn('/aksi/batal',page);self.assertIn('Dibuat</strong>',page);self.assertIn('26-12-2026 01:02 WIB · oleh staf@contoh.test',page)
        page=view.detail({**order,'diterima':True})
        for gone in('/aksi/batal','/ubah'):self.assertNotIn(gone,page)
        self.assertIn('/duplikat',page)
        def reader(got):return N(execute=lambda *_:N(fetchone=lambda:[{'items':[{'received':got}]}]))
        with patch.dict('os.environ',{'LAJUR_RECEIVING_ENABLED':'1'}):
            self.assertTrue(domain.received(reader('0.5'),uuid4(),uuid4()));self.assertFalse(domain.received(reader('0'),uuid4(),uuid4()))


if __name__=='__main__':unittest.main()

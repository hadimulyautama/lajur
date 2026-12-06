"""Order DP successor entry tests; ASGI/mocks only, no DB grants or writes."""
from contextlib import ExitStack,contextmanager
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import Mock,patch
from uuid import UUID
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from app import pemesanan_web as screen,pemesanan_tampilan as view,pemesanan_dp47_read as reads,list_paging
from app import penjualan47_gate as package,dp_pemesanan_gate as old_gate,dp_pemesanan_read as old_reads,dp_pemesanan_form as old_forms,dp_pemesanan_tampilan as old_view,dp_pemesanan as old_domain,pengiriman_gate as ship_gate
from test_pemesanan_form import order_record
from test_penawaran_form import ACTIVE,ROOT,CSRF

DP=UUID('20000000-0000-0000-0000-000000000001');FUND=UUID('20000000-0000-0000-0000-000000000002')
EVENT=UUID('20000000-0000-0000-0000-000000000003');ACTOR=ACTIVE[0];WHEN=datetime(2026,12,6,tzinfo=timezone.utc)


def summary():return dict(neto_minor=9000,ppn_minor=1000,diterima_minor=10000,dialokasikan_minor=3000,direfund_minor=1000,tersedia_minor=6000)


def fund(order):
    item=order['snapshot']['item'][0]['id']
    return dict(id=str(FUND),akar_id=str(DP),nomor='DPB-2026-1',legacy=False,total_minor=10000,tersedia_minor=6000,dialokasikan_minor=3000,direfund_minor=1000,
       item=[dict(pesanan_item_id=item,tersedia_minor=6000,neto_tersedia_minor=5500,ppn_tersedia_minor=500,belum_tercakup_minor=4000)])


def event(*,old=False,effective=True,kind='uang_muka',revision=1):
    slug={'uang_muka':'uang-muka','alokasi':'alokasi-dp','refund':'refund'}[kind]
    current='/penjualan/pemesanan/'+str(ROOT)+'/dp/'+str(DP)if old else'/penjualan/barang/'+slug+'/'+str(DP)
    return dict(mesin='45'if old else'47',jenis=kind,akar_id=DP,id=EVENT,revisi=revision,aksi='terima'if old else'buat',tanggal='2026-12-06',waktu=WHEN,pengguna_id=ACTOR,
      nomor='DPJ-2026-1'if old else'REF-2026-1'if kind=='refund'else'DPB-2026-1',total_minor=1000,referensi='<referensi>',akun_kas='1101',efektif=effective,
      sumber_nomor='DPB-2026-1'if kind!='uang_muka'else None,sumber_akar=DP if kind!='uang_muka'else None,sumber_mesin='47'if kind!='uang_muka'else None,
      url=(current if effective else None)if old else current+'?versi='+str(revision),current_url=current,
      **({'sumber_url':'/penjualan/barang/uang-muka/'+str(DP)}if kind!='uang_muka'else{}))


class OrderDPEntry(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close);self.conn=Mock();self.modes=[];self.record=order_record()
        @contextmanager
        def principal(active,*,read_snapshot=False):self.modes.append(read_snapshot);yield self.conn
        patches=[patch.object(screen,'session_for',return_value=ACTIVE),patch.object(screen,'available'),patch.object(screen,'get_record',side_effect=lambda *a:deepcopy(self.record)),patch.object(screen.reads,'history',return_value=[]),patch.object(screen,'names'),patch.object(screen.web,'_principal',side_effect=principal),patch.object(screen.web,'_stream_page',side_effect=lambda title,active,request,load,scaffold,**kw:HTMLResponse(load())),patch.object(package,'installed',return_value=True),patch.object(package,'ready',return_value=True),patch.object(package,'configured',return_value=True),patch.object(ship_gate,'installed',return_value=False),patch.object(old_gate,'installed',return_value=True),patch.object(old_gate,'ready',return_value=True),patch.object(old_gate,'enabled',return_value=True),patch.object(old_reads,'summary',side_effect=AssertionError('legacy aggregate used')),patch.object(old_reads,'listing',side_effect=AssertionError('legacy history used')),patch.object(old_reads,'options',side_effect=AssertionError('legacy options used')),patch.object(old_forms,'initial',side_effect=AssertionError('legacy form used')),patch.object(old_domain,'tax_blocked',side_effect=AssertionError('legacy tax block used')),patch.object(reads,'summary',return_value=summary()),patch.object(reads,'funds',return_value=dict(items=[fund(self.record)],page=1,more=False)),patch.object(reads,'history',return_value=[event(old=True,effective=False),event(kind='refund')])]
        for item in patches:self.stack.enter_context(item)
        app=FastAPI();app.add_middleware(list_paging.ListPreferences);app.include_router(screen.router)
        self.client=TestClient(app);self.client.cookies.set('lajur_csrf',CSRF);self.addCleanup(self.client.close)
    def get(self,query=''):return self.client.get(screen.BASE+'/'+str(ROOT)+query)

    def test_modern_cta_uses_complete_form_not_old_inline_form(self):
        response=self.get();self.assertEqual(response.status_code,200,response.text)
        self.assertIn('data-dp-entry-link href="'+screen.BASE+'/'+str(ROOT)+'/dp/baru"',response.text)
        self.assertNotIn('href="#dp-form"',response.text);self.assertNotIn('data-dp-editor',response.text)
        old_forms.initial.assert_not_called();old_domain.tax_blocked.assert_not_called();old_reads.summary.assert_not_called()
        self.assertTrue(self.modes);self.assertTrue(all(self.modes))

    def test_whole_summary_distinct_from_current_fund_page_and_peritem(self):
        total=summary();total.update(diterima_minor=900000,tersedia_minor=896000)
        reads.summary.return_value=total
        response=self.get();self.assertEqual(response.status_code,200)
        self.assertIn('seluruh sumber pesanan',response.text);self.assertIn('Produk contoh',response.text)
        self.assertIn('DP tersedia pada item',response.text);self.assertIn('Komponen PPN sumber tersisa',response.text)
        self.assertIn(view.money(896000),response.text);self.assertIn(view.money(6000),response.text)
        self.assertNotIn('Sisa nilai pesanan',response.text)

    def test_legacy_historical_snapshot_has_no_false_version_link_and_refund_keeps_source(self):
        response=self.get();body=response.text
        self.assertEqual(response.status_code,200);self.assertIn('Diganti · historis',body);self.assertIn('Buka transaksi terkini',body)
        self.assertNotIn('/dp/'+str(DP)+'?versi=',body)
        self.assertIn('/refund/'+str(DP)+'?versi=1',body);self.assertIn('DPB-2026-1 — sumber terkini',body)
        self.assertIn('Riwayat DP dan penyelesaian — seluruh waktu',body);self.assertIn('&lt;referensi&gt;',body)

    def test_unready_successor_is_503_without_legacy_fallback(self):
        package.ready.return_value=False
        response=self.get();self.assertEqual(response.status_code,503)
        reads.summary.assert_not_called();old_reads.summary.assert_not_called();old_forms.initial.assert_not_called()

    def test_paused_successor_keeps_reads_but_disables_new_dp(self):
        package.configured.return_value=False
        response=self.get();self.assertEqual(response.status_code,200)
        self.assertNotIn('data-dp-entry-link',response.text);self.assertIn('Penerimaan DP sedang dijeda',response.text)
        reads.summary.assert_called_once()

    def test_fully_delivered_order_explains_invoice_receipt_instead_of_new_advance(self):
        line=self.record['snapshot']['isian']['item'][0]
        self.record['fulfilment']={line['id']:line['jumlah']}
        response=self.get();self.assertEqual(response.status_code,200)
        self.assertNotIn('data-dp-entry-link',response.text);self.assertIn('bukan DP baru',response.text)

    def test_baseline45_keeps_existing_section_and_anchor(self):
        package.installed.return_value=False
        old_reads.summary.side_effect=None;old_reads.summary.return_value=dict(total_dp_minor=3000,sisa_minor=47000)
        old_reads.listing.side_effect=None;old_reads.listing.return_value=[]
        old_reads.options.side_effect=None;old_reads.options.return_value={}
        old_forms.initial.side_effect=None;old_forms.initial.return_value={}
        old_domain.tax_blocked.side_effect=None;old_domain.tax_blocked.return_value=False
        with patch.object(old_view,'section',return_value='<section data-baseline45>existing form</section>')as section:
            response=self.get()
        self.assertEqual(response.status_code,200);self.assertIn('href="#dp-form"',response.text);self.assertIn('data-baseline45',response.text)
        section.assert_called_once();reads.summary.assert_not_called();reads.funds.assert_not_called()

    def test_history_uses_global_page_size_but_sources_fixed40(self):
        response=self.get('?dp_page=4&dp_funds_page=2&per_page=20')
        self.assertEqual(response.status_code,200);self.assertEqual(reads.history.call_args.args[-1],4);self.assertEqual(reads.funds.call_args.args[-1],2)
        self.assertIn('data-list-size="20"',response.text);self.assertIn('Sumber DP · 40 per halaman · halaman 2',response.text)
        self.assertIn('dp_funds_page=1',response.text)

    def test_deleted_order_readable_without_new_dp(self):
        self.record['status']='dihapus'
        response=self.get();self.assertEqual(response.status_code,200);self.assertNotIn('data-dp-entry-link',response.text)
        self.assertIn('Pesanan sudah dihapus.',response.text)

    def test_historical_order_does_not_mix_in_current_dp_entry_or_balances(self):
        self.record['revisi']=2;older=order_record();older['historical']=True
        with patch.object(screen.reads,'version',return_value=older):response=self.get('?versi=1')
        self.assertEqual(response.status_code,200);self.assertNotIn('data-dp-entry-link',response.text)
        reads.summary.assert_not_called();old_forms.initial.assert_not_called()


class CanonicalReadContracts(unittest.TestCase):
    def test_summary_reconciles_legacy_modern_allocations_and_refunds_not_page(self):
        conn=Mock();conn.execute.return_value.fetchone.return_value=(9000,1000,10000,4000,2000)
        self.assertEqual(reads.summary(conn,ROOT),dict(neto_minor=9000,ppn_minor=1000,diterima_minor=10000,dialokasikan_minor=4000,direfund_minor=2000,tersedia_minor=4000))
        statement,args=conn.execute.call_args.args
        self.assertNotIn('LIMIT',statement);self.assertEqual(args,(ROOT,ROOT,ROOT,ROOT))
        self.assertIn("r.tujuan='uang_muka'",statement);self.assertIn('lajur.refund_penjualan47',statement)
        for invalid in((9000,1000,10001,0,0),(9000,1000,10000,9000,2000)):
            conn.execute.return_value.fetchone.return_value=invalid
            with self.assertRaises(ValueError):reads.summary(conn,ROOT)

    def test_fund_page_is_canonical_api40_plus_one_not_total_aggregate(self):
        conn=Mock()
        with patch.object(reads.api,'request',return_value=[dict(id=str(i))for i in range(41)])as request:
            result=reads.funds(conn,ROOT,3)
        self.assertEqual(len(result['items']),40);self.assertTrue(result['more'])
        request.assert_called_once_with(conn,'daftar_dana_pesanan53',dict(order=ROOT,page=3,limit=40))

    def test_history_latest_and_historical_urls_exact_no_duplicate_adopted_dp(self):
        keys=('mesin','jenis','akar_id','id','revisi','aksi','tanggal','waktu','pengguna_id','nomor','total_minor','referensi','akun_kas','efektif','sumber_nomor','sumber_akar','sumber_mesin')
        a=event(old=True,effective=False);b=event(old=True,effective=True,revision=2);c=event(effective=False)
        conn=Mock();conn.execute.return_value.fetchall.return_value=[tuple(x[key]for key in keys)for x in(a,b,c)]
        with patch.object(reads.paging,'size',return_value=20),patch.object(reads.paging,'offset',return_value=60):rows=reads.history(conn,ROOT,4)
        self.assertIsNone(rows[0]['url']);self.assertNotIn('?versi=',rows[1]['url']);self.assertTrue(rows[2]['url'].endswith('?versi=1'))
        statement,args=conn.execute.call_args.args;self.assertEqual(args[-2:],(21,60))
        self.assertEqual(statement.count("e.jenis='uang_muka'"),1);self.assertIn("'45','uang_muka'",statement)
        self.assertNotRegex(statement,r'(?i)\b(?:INSERT|UPDATE|DELETE)\b')

if __name__=='__main__':unittest.main()

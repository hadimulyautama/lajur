"""Read failures must not be presented as uncertain posting; no external DB."""
import sys,os,unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from types import SimpleNamespace
import psycopg
from starlette.datastructures import FormData
from fastapi.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_web as ui,pembelian_barang as domain,utang_pemasok
from test_pembelian_barang import values


def data_for(mode,action='hitung'):
    v=values()
    if mode=='baru':rows=list(v.items())
    else:
        head={k:v.get(k,'') for k in domain.CORRECTION_FIELDS};head['sumber']=str(uuid4());rows=list(head.items())
        if mode=='ubah':rows.extend((k,v[k]) for k in domain.ITEM_FIELDS)
    return FormData([*rows,('aksi',action)])


class Outcome(unittest.TestCase):
    def test_native_read_failure_is_not_uncertain_save_all_protocols(self):
        for mode in ('baru','ubah','hapus'):
            with self.subTest(mode=mode),patch.object(ui,'authorize',return_value=(uuid4(),uuid4(),'session')),patch.object(ui.web,'_principal',side_effect=psycopg.OperationalError('synthetic outage')),patch.object(ui,'response_page',side_effect=lambda title,body,session,code:SimpleNamespace(body=body,code=code)):
                r=ui.save(SimpleNamespace(),mode,uuid4(),data_for(mode))
            self.assertEqual(r.code,503);self.assertIn('Tidak ada perubahan disimpan.',r.body)
            self.assertNotIn('Hasil penyimpanan belum dapat dipastikan',r.body)
            self.assertIn('data-uncertain="0"',r.body);self.assertNotIn('data-retry',r.body.split('</form>')[0])

    def test_json_read_connection_failure_has_no_posting_receipt(self):
        for mode in ('baru','ubah','hapus'):
            with self.subTest(mode=mode),patch.object(ui,'authorize',return_value=(uuid4(),uuid4(),'session')),patch.object(ui.web,'_principal',side_effect=psycopg.OperationalError('synthetic outage')),patch.object(ui,'checked_json',side_effect=lambda request,active,result,status_code=200:(result,status_code)):
                result,code=ui.preview(SimpleNamespace(),mode,uuid4(),data_for(mode))
            self.assertEqual(code,503);self.assertIn('Tidak ada perubahan disimpan.',result['error']);self.assertNotIn('fingerprint',result)

    def test_paused_save_never_enters_writer_or_offers_uncertain_retry(self):
        for mode in ('baru','ubah','hapus'):
            with self.subTest(mode=mode),patch.object(ui,'authorize',return_value=(uuid4(),uuid4(),'session')),patch.object(ui.gate,'writable',return_value=False),patch.object(ui.web,'_principal',side_effect=psycopg.OperationalError('reload unavailable')),patch.object(ui,'response_page',side_effect=lambda title,body,session,code:SimpleNamespace(body=body,code=code)),patch.object(domain,'store',side_effect=AssertionError('writer entered')):
                r=ui.save(SimpleNamespace(),mode,uuid4(),data_for(mode,'simpan'))
            self.assertEqual(r.code,503);self.assertIn('data-uncertain="0"',r.body);self.assertIn('Tidak ada perubahan disimpan.',r.body)

    def test_delete_returns_original_document_status_instead_of_internal_inverse(self):
        from contextlib import nullcontext
        data=data_for('hapus','simpan');source=data['sumber'];inverse=uuid4()
        with patch.object(ui,'authorize',return_value=(uuid4(),uuid4(),'session')),patch.object(ui.gate,'writable',return_value=True),patch.object(ui.web,'_principal',return_value=nullcontext(object())),patch.object(ui,'available',return_value=True),patch.object(domain,'store_deletion',return_value=inverse):
            response=ui.save(SimpleNamespace(),'hapus',uuid4(),data)
        self.assertEqual(response.status_code,303)
        self.assertEqual(response.headers['location'],ui.BASE+'/'+source)
        self.assertNotIn(str(inverse),response.headers['location'])

    def test_module_specific_document_links(self):
        ident=uuid4();self.assertEqual(utang_pemasok.source_url('biaya',ident),'/biaya/dokumen/'+str(ident));self.assertEqual(utang_pemasok.source_url('pembelian',ident),ui.BASE+'/'+str(ident))
        with self.assertRaises(KeyError):utang_pemasok.source_url('https://outside.invalid',ident)


class Scaffold(unittest.IsolatedAsyncioTestCase):
    async def test_form_controls_and_navigation_precede_any_source_query(self):
        request=SimpleNamespace(url=SimpleNamespace(path=ui.BASE+'/baru'),cookies={'lajur_csrf':'fixture'});active=('actor','company','session');calls=[]
        with patch.dict(os.environ,{'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1'}),patch.object(ui,'session_for',return_value=active),patch.object(ui.web,'_session',return_value=active),patch.object(ui.web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(ui.web,'_principal',side_effect=lambda *args,**kwargs:calls.append('query') or (_ for _ in ()).throw(psycopg.OperationalError('not yet'))):
            r=ui.form_page(request);first=await anext(r.body_iterator)
        self.assertEqual(calls,[])
        for label in ('Penawaran','Pemesanan','Tagihan','Simpan Pembelian','Nomor faktur pemasok','Pembayaran: Bayar Nanti','data-loading="1"','aria-current="page"'):self.assertIn(label,first)


class ShortForm(unittest.TestCase):
    def form(self,**changes):
        values=dict(csrf='c',company=str(uuid4()),permintaan=str(uuid4()),asal='',fingerprint='',referensi='',pemasok='',gudang='',tanggal='26-12-2026',tanggal_faktur='',jatuh_tempo='',nomor_faktur='',akun_utang='2100',items=[dict(produk='',satuan='',jumlah='',nilai='')])
        return ui.editor(uuid4(),{**values,**changes},dict(ppn_siap=True))
    def test_optional_fields_wait_in_a_closed_section_and_stay_in_the_form(self):
        html=self.form();extra=html[html.index('data-extra'):html.index('</details><section class="impact"')]
        for name in('jatuh_tempo','akun_utang','referensi'):self.assertIn('name="'+name+'"',extra);self.assertEqual(html.count('name="'+name+'"'),1)
        self.assertTrue(extra.startswith('data-extra><summary>'));self.assertIn('valuta asing belum tersedia',html)
    def test_section_opens_when_it_still_needs_an_answer(self):
        for changes in(dict(akun_utang=''),dict(referensi='FP-1'),dict(items=[dict(produk='',satuan='',jumlah='',nilai='',mode_pajak='termasuk')])):
            with self.subTest(changes=changes):self.assertIn('data-extra open>',self.form(**changes))


if __name__=='__main__':unittest.main()

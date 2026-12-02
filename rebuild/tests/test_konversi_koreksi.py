"""Lifecycle form contracts and exact presentation; DB/browser QA is separate."""
import copy,re,subprocess,sys,unittest
from datetime import date
from pathlib import Path
from uuid import uuid4
from html.parser import HTMLParser
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import konversi_koreksi as domain,konversi_koreksi_tampilan as view,konversi_tampilan as form,konversi_koreksi_web as routes
from test_konversi_produk import seed,body


def sample():
    values=seed();values.update(jenis='ubah',sumber=str(uuid4()),kontrak='konversi-multioutput30-v1',dasar_alokasi='',samping=[],label_produk='QA33 P',label_gudang='QA33 G')
    row=dict(id=values['sumber'],gudang=values['gudang'],produk=values['produk'],revisi=1,tanggal=date.fromisoformat('-'.join(reversed(values['tanggal'].split('-')))),nomor='KP-2026-1')
    return values,row


def transport(values):
    return FormData(body(values)+[(k,values[k]) for k in ('sumber','jenis','kontrak','dasar_alokasi')]+[(prefix+'_'+k,r[k]) for prefix,keys in {'samping':('produk','satuan','jumlah','nilai')}.items() for r in values.get(prefix,[]) for k in keys])


def operation():
    raw,main,side=(str(uuid4()) for _ in range(3))
    def item(pid,sku,q,v):return dict(produk=pid,sku=sku,nama=sku,dasar='kg',jumlah_dasar=str(q),nilai=v)
    old=dict(bahan=[item(raw,'R',5,55000)],hasil=item(main,'P',4,60000),biaya=[dict(akun='5400',nama='Proses',nilai=10000)],referensi='Lama')
    old['semua_hasil']=[old['hasil'],item(side,'S',1,5000)]
    new=dict(bahan=[item(raw,'R',6,70000)],hasil=item(main,'P',5,74000),biaya=[dict(akun='5400',nama='Proses',nilai=12000)])
    new['semua_hasil']=[new['hasil'],item(side,'S',1,8000)]
    balances=[dict(produk=pid,sku=sku,nama=sku,dasar='kg',sebelum_jumlah=str(q),sebelum_nilai=str(v),sesudah_jumlah=str(bq),sesudah_nilai=str(bv)) for pid,sku,q,v,bq,bv in [(raw,'R',5,75000,10,130000),(main,'P',4,60000,0,0),(side,'S',1,5000,0,0)]]
    return dict(jenis='ubah',tanggal='2026-12-02',sumber=old,pengganti=new,dampak_hapus=balances,input=dict(referensi='Baru'))


class _FailContext:
    def __enter__(self):
        import psycopg
        raise psycopg.OperationalError('fixture recovery unavailable')
    def __exit__(self,*args):return False

class Lifecycle(unittest.TestCase):
    def test_form_roundtrip_and_source_kind(self):
        values,row=sample();parsed=domain.form_values(transport(values))
        self.assertEqual(parsed['sumber'],values['sumber']);self.assertEqual(domain.parameters(parsed,row)['jumlah'],'1')
    def test_duplicate_source_rejected(self):
        values,_=sample()
        with self.assertRaises(domain.Invalid):domain.form_values(FormData(transport(values).multi_items()+[('sumber',str(uuid4()))]))
    def test_unknown_kind_rejected(self):
        values,_=sample();values['jenis']='overwrite'
        with self.assertRaises(domain.Invalid):domain.form_values(transport(values))
    def test_fixed_header_rejects_tampering(self):
        values,row=sample()
        for key,bad in [('gudang',str(uuid4())),('tanggal','01-01-2026'),('produk',str(uuid4())),('revisi_formula','2')]:
            with self.subTest(key=key),self.assertRaises(domain.Invalid):domain.parameters(dict(values,**{key:bad}),row)
    def test_exact_fractional_quantity_and_process_cost(self):
        values,row=sample();values.update(jumlah_hasil='0,000001',biaya=[dict(akun='5400',nilai='0,01')])
        parsed=domain.parameters(values,row);self.assertEqual(parsed['jumlah'],'0.000001');self.assertEqual(parsed['biaya'][0]['nilai'],1)
    def test_byproduct_unknown_and_zero_are_distinct(self):
        values,row=sample();values.update(dasar_alokasi='QA',samping=[dict(produk=str(uuid4()),satuan='kg',jumlah='0',nilai='')])
        with self.assertRaises(domain.Invalid):domain.parameters(values,row)
        values['samping'][0]['nilai']='0';self.assertEqual(domain.parameters(values,row)['samping'][0]['nilai'],0)
    def test_delete_sends_no_replacement(self):
        values,row=sample();values['jenis']='hapus';self.assertEqual(domain.parameters(values,row),{})
    def test_correction_cancel_and_save_endpoint(self):
        values,row=sample();ident=uuid4();html=form.editor(ident,values,correction=dict(nomor=row['nomor']))
        self.assertIn('/aksi/'+str(ident)+'/simpan',html);self.assertIn('Simpan Perubahan',html)
        self.assertIn('href="'+domain.BASE+'/'+values['sumber']+'">Batal',html)
        self.assertNotIn('Ganti formula — mulai formulir baru',html)
    def test_uncertain_correction_keeps_retry_and_right_status(self):
        values,row=sample();html=form.editor(uuid4(),values,uncertain=True,correction=dict(nomor=row['nomor']))
        self.assertIn('/aksi/status/'+values['permintaan'],html);self.assertIn('data-retry',html)
        self.assertLess(html.index('class="recovery-summary"'),html.index('<fieldset disabled>'))
        self.assertEqual(html.count('name="sumber"'),1)
    def test_user_text_not_rewritten_when_status_endpoint_changes(self):
        values,row=sample();values['referensi']=domain.BASE+'/status/'+values['permintaan']
        html=form.editor(uuid4(),values,uncertain=True,correction=dict(nomor=row['nomor']))
        self.assertIn('value="'+values['referensi']+'"',html)
    def test_delete_script_stays_adjacent_to_form(self):
        values,row=sample();values['jenis']='hapus';html=view.deletion(uuid4(),values,row)
        self.assertIn('</form><script>(()=>{',html);self.assertNotIn('/*CORRECTION_CLIENT*/',html)
    def test_stock_comparison_uses_restored_base_and_new_effect(self):
        op=operation();rows=view.stock_effects(op)
        self.assertEqual([(r['akhir_jumlah'],r['akhir_nilai']) for r in rows],[('4',60000),('5',74000),('1',8000)])
    def test_self_input_is_netted_once(self):
        op=operation();raw=op['pengganti']['bahan'][0]['produk'];op['pengganti']['hasil']['produk']=raw
        rows=view.stock_effects(op);self.assertEqual((rows[0]['akhir_jumlah'],rows[0]['akhir_nilai']),('9',134000))
    def test_delete_returns_base_without_forward_delta(self):
        op=operation();op.update(jenis='hapus',pengganti=None)
        self.assertEqual([(r['akhir_jumlah'],r['akhir_nilai']) for r in view.stock_effects(op)],[('10',130000),('0',0),('0',0)])
    def test_comparison_is_safe_and_dates_are_day_month_year(self):
        op=operation();op['sumber']['bahan'][0]['nama']='<img src=x onerror=bad()>'
        html=view.comparison(op);self.assertNotIn('<img src=',html);self.assertIn('&lt;img',html)
        self.assertIn('02-12-2026',html);self.assertIn('Perubahan dokumen',html);self.assertIn('Dampak saldo gudang saat ini',html)
    def test_status_actions_are_not_offered_for_deleted_source(self):
        values,row=sample();state=dict(status='Dihapus',op=(uuid4(),'hapus',None,None,None),parent=None,reason='',edit_reason='')
        html=view.actions(row,state,writable=True);self.assertIn('Dihapus',html);self.assertNotIn('/ubah"',html);self.assertNotIn('/hapus"',html)
    def test_output_units_allow_valid_alternative(self):
        values,row=sample();row.update(payload=dict(satuan='kg'),snapshot=dict(formula=dict(snapshot={}),metode='FIFO'))
        opts=dict(barang=dict(items=[dict(value=str(row['produk']),units=[dict(code='kg',label='Kilogram'),dict(code='g',label='Gram')])]))
        self.assertEqual([u['code'] for u in routes.recipe(row,opts)['output_units']],['kg','g'])
    def test_new_conversion_chooser_remains_available(self):
        html=form.chooser(uuid4())
        self.assertIn('Gunakan formula',html);self.assertIn('method="get"',html)
    def test_uncertain_fallback_needs_no_database_metadata(self):
        values,row=sample();fallback=dict(id=values['sumber'],produk=values['produk'],nomor='yang dipilih',payload=dict(satuan=values['satuan_hasil']),snapshot=dict(formula=dict(snapshot={}),metode=''))
        html=routes.render(uuid4(),values,fallback,{},error='Hasil belum pasti',uncertain=True)
        self.assertIn('data-retry',html);self.assertIn('/aksi/status/'+values['permintaan'],html)
        self.assertIn('value="'+values['permintaan']+'"',html)
    def test_main_units_are_separate_from_forty_row_skus(self):
        from unittest.mock import patch
        values,_=sample();options=dict(barang=dict(items=[dict(value=str(uuid4()),units=[]) for _ in range(40)]))
        units=[dict(code='kg',label='kg'),dict(code='g',label='g')]
        with patch.object(routes.conversion,'options',return_value=options),patch.object(routes.conversion,'choices',return_value=dict(items=[dict(value=values['produk'],units=units)])):
            actual=routes.options_for(object(),values)
        self.assertEqual(actual['satuan_utama'],units);self.assertEqual(len(actual['barang']['items']),40)
    def _save_error(self,values,*,uncertain=False):
        from contextlib import nullcontext
        from unittest.mock import patch
        from types import SimpleNamespace
        import psycopg
        active=(uuid4(),uuid4())
        principals=[nullcontext(object()),nullcontext(object())]
        if uncertain:principals[1]=_FailContext()
        response=lambda title,body,active,status_code=200,**kw:(status_code,body)
        with patch.object(routes.original,'authorize',return_value=active),patch.object(routes.web,'_principal',side_effect=principals),patch.object(routes,'available'),patch.object(routes.domain,'receipt',return_value=None),patch.object(routes.gate,'writable',return_value=True),patch.object(routes,'response_page',side_effect=response):
            if uncertain:
                with patch.object(routes.domain,'store',side_effect=psycopg.OperationalError('fixture disconnected')):return routes.save(SimpleNamespace(),uuid4(),transport(values))
            return routes.save(SimpleNamespace(),uuid4(),transport(values))
    def test_invalid_source_yields_422_preserving_inputs(self):
        values,_=sample();values['sumber']='invalid-source';values['referensi']='Isian perlu dipertahankan'
        code,html=self._save_error(values)
        self.assertEqual(code,422);self.assertIn(values['referensi'],html);self.assertIsNone(re.search(r'<button[^>]*data-retry',html))
    def test_uncertain_write_and_failed_metadata_read_still_recover(self):
        values,_=sample();values['fingerprint']='a'*64
        code,html=self._save_error(values,uncertain=True)
        self.assertEqual(code,503);self.assertIn('data-retry',html);self.assertIn('/aksi/status/'+values['permintaan'],html)
        self.assertIn('value="'+values['fingerprint']+'"',html)
    def test_actual_editor_separates_main_units_from_picker_collections(self):
        values,row=sample();row.update(payload=dict(satuan='kg'),snapshot=dict(formula=dict(snapshot=dict(produk=dict(sku='QA33-P',nama='Utama'),hasil_samping=[])),metode='FIFO'))
        opts=dict(barang=dict(items=[]),satuan_utama=[dict(code='kg',label='Kilogram'),dict(code='g',label='Gram')])
        html=routes.render(uuid4(),values,row,opts)
        self.assertIn('Simpan Perubahan',html);self.assertIn('value="g"',html)
        self.assertNotIn('"satuan_utama"',html)
    def test_parent_context_is_near_status_before_action_links(self):
        values,row=sample();parent=(uuid4(),uuid4(),None,None,'KP-2026-1')
        state=dict(status='Tercatat',op=None,parent=parent,reason='',edit_reason='')
        html=view.actions(row,state,writable=True)
        self.assertLess(html.index('Menggantikan KP-2026-1'),html.index('Ubah Konversi'))
        self.assertIn('bukan proses produksi baru',html)
    def test_correction_calculation_context_is_folded_and_explicit(self):
        from test_konversi_sumber import recorded
        values,row=sample();snap=recorded()['snapshot']
        html=form.editor(uuid4(),values,snap=snap,correction=dict(nomor=row['nomor'],comparison='<h3>Perubahan dokumen</h3>'))
        self.assertIn('<details data-correction-calculation>',html)
        self.assertIn('bukan saldo gudang saat ini',html)
        self.assertLess(html.index('Perubahan dokumen'),html.index('<details data-correction-calculation>'))
    def test_new_scripts_parse(self):
        for html in (view.CLIENT,view.DELETE_SCRIPT):
            for source in re.findall(r'<script>(.*?)</script>',html,flags=re.S):
                result=subprocess.run(['node','--check'],input=source,text=True,capture_output=True)
                self.assertEqual(result.returncode,0,result.stderr)

if __name__=='__main__':unittest.main()

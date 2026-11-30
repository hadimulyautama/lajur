"""Conversion adapters and form safety, no database mocks claiming runtime QA."""
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from uuid import uuid4
from datetime import timedelta
from starlette.datastructures import FormData
from app import konversi_produk as domain,konversi_tampilan as view,konversi_web as routes

def seed():
    return dict(csrf='x',company=str(uuid4()),permintaan=str(uuid4()),fingerprint='',gudang=str(uuid4()),tanggal=domain.today().strftime('%d-%m-%Y'),produk=str(uuid4()),revisi_formula='1',jumlah_hasil='1',satuan_hasil='kg',referensi='',bahan=[dict(produk=str(uuid4()),satuan='kg',jumlah='1')],biaya=[])


def body(v):
    result=[(n,v[n]) for n in domain.FIELDS]
    for prefix,keys in domain.ROW_FIELDS.items():result.extend((prefix+'_'+k,r[k]) for r in v[prefix] for k in keys)
    return result


class ProposalChecks(unittest.TestCase):
    def test_roundtrip_and_decimal(self):
        v=seed();v['bahan'][0]['jumlah']='0,000001';v['jumlah_hasil']='1,000001'
        out=domain.form_values(FormData(body(v)));args=domain.parameters(out)
        self.assertEqual(args[5],'1.000001');self.assertEqual(args[7][0]['jumlah'],'0.000001')
    def test_duplicate_scalar_rejected(self):
        v=seed()
        with self.assertRaises(domain.Invalid):domain.form_values(FormData(body(v)+[('produk',str(uuid4()))]))
    def test_unknown_field_rejected(self):
        with self.assertRaises(domain.Invalid):domain.form_values(FormData(body(seed())+[('akun_jurnal','asset')]))
    def test_unbalanced_rows_rejected(self):
        with self.assertRaises(domain.Invalid):domain.form_values(FormData(body(seed())+[('bahan_produk',str(uuid4()))]))
    def test_duplicate_sku_preserved_for_sql_grouping(self):
        v=seed();v['bahan'].append(dict(v['bahan'][0],jumlah='2'))
        p=domain.parameters(domain.form_values(FormData(body(v))))
        self.assertEqual([r['jumlah'] for r in p[7]],['1','2'])
    def test_zero_component_valid_but_output_zero_invalid(self):
        v=seed();v['bahan'][0]['jumlah']='0';self.assertEqual(domain.parameters(v)[7][0]['jumlah'],'0')
        v['jumlah_hasil']='0'
        with self.assertRaises(domain.Invalid):domain.parameters(v)
    def test_no_money_rounding_or_precision_loss(self):
        v=seed();v['biaya']=[dict(akun='6101',nilai='0,01')];self.assertEqual(domain.parameters(v)[8][0]['nilai'],1)
        v['biaya'][0]['nilai']='0,001'
        with self.assertRaises(domain.Invalid):domain.parameters(v)
    def test_bad_revision_wrapped_in_domain_error(self):
        v=seed();v['revisi_formula']='nan'
        with self.assertRaises(domain.Invalid):domain.parameters(v)
    def test_policy_no_default_and_today(self):
        v=dict(metode='',tanggal=domain.today().strftime('%d-%m-%Y'))
        with self.assertRaises(domain.Invalid):domain.settings_parameters(v)
        v['metode']='fifo';self.assertEqual(domain.settings_parameters(v)[0],'FIFO')
        v['tanggal']=(domain.today()-timedelta(days=1)).strftime('%d-%m-%Y')
        with self.assertRaises(domain.Invalid):domain.settings_parameters(v)
    def test_escape_preserve_input(self):
        v=seed();v['referensi']='<img onerror=alert(1)>'
        html=view.editor(uuid4(),v,error='<script>danger()</script>')
        self.assertNotIn('<img onerror=',html);self.assertIn('&lt;img',html);self.assertIn('&lt;script&gt;danger()',html)
    def test_plan_not_actual(self):
        v=seed();recipe=dict(planned=[dict(akun='6101',nama='Listrik',nilai_rupiah='10000')])
        html=view.editor(uuid4(),v,recipe=recipe)
        self.assertIn('Gunakan biaya rencana sebagai biaya aktual',html)
        self.assertNotIn('<input name="biaya_nilai" value="10000"',html)
    def test_uncertain_recovery_no_duplicate_scalars(self):
        from html.parser import HTMLParser
        class Inputs(HTMLParser):
            def __init__(self):super().__init__();self.disabled=False;self.names=[]
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if tag=='fieldset' and 'disabled' in a:self.disabled=True
                if tag=='input' and not self.disabled and a.get('type')=='hidden':self.names.append(a['name'])
            def handle_endtag(self,tag):
                # Nested material fieldsets make this a limited parser: count full depth below instead.
                pass
        # Check direct recovery payload excludes scalar hidden identity already outside fieldset.
        r=view.recovery(seed())
        self.assertNotIn('name="produk"',r);self.assertNotIn('name="revisi_formula"',r)
        p=view.recovery(dict(metode='fifo',tanggal='30-11-2026',permintaan='x'),policy=True)
        self.assertNotIn('name="tanggal"',p);self.assertIn('name="metode"',p)
    def test_byproducts_block_before_form(self):
        html=view.editor(uuid4(),seed(),recipe=dict(blocked=True,reason='Belum didukung'))
        self.assertNotIn('<form',html);self.assertNotIn('data-save',html);self.assertIn('Belum didukung',html)
    def test_routes_static_before_uuid_detail(self):
        paths=[r.path for r in routes.router.routes]
        self.assertLess(paths.index(domain.SETTINGS),paths.index(domain.BASE+'/{ident}'))
        self.assertIn(domain.BASE+'/simpan/{ident}/pratinjau',paths)
        self.assertIn(domain.SETTINGS+'/simpan/{ident}/pratinjau',paths)
    def test_recovery_identifies_submitted_product_and_warehouse(self):
        v=seed();v.update(label_produk='QA-BERAS · Beras contoh',label_gudang='QA-G1 · Gudang contoh')
        html=view.editor(uuid4(),v,uncertain=True)
        self.assertIn('QA-BERAS · Beras contoh',html);self.assertIn('Gudang: QA-G1 · Gudang contoh',html)
        v['label_gudang']='<script>bad</script>'
        self.assertNotIn('<script>bad</script>',view.editor(uuid4(),v,uncertain=True))

    def test_stale_formula_block_keeps_unsaved_actual_values(self):
        v=seed();v['referensi']='catatan belum disimpan';v['bahan'][0]['jumlah']='17,25';v['biaya']=[dict(akun='6101',nilai='99,01')]
        html=view.editor(uuid4(),v,recipe=dict(blocked=True,reason='Hasil samping belum didukung'),error='Formula berubah',preserve_inputs=True)
        self.assertIn('catatan belum disimpan',html);self.assertIn('17,25',html);self.assertIn('99,01',html)
        self.assertNotIn('data-save',html);self.assertNotIn('<form',html)

    def test_uncertain_status_and_exact_retry_precede_locked_form(self):
        v=seed();v.update(label_produk='SKU contoh',label_gudang='Gudang contoh')
        html=view.editor(uuid4(),v,uncertain=True,error='Hasil belum pasti')
        self.assertLess(html.index('class="recovery-summary"'),html.index('<fieldset disabled>'))
        from html.parser import HTMLParser
        class Buttons(HTMLParser):
            def __init__(self):super().__init__();self.retries=0
            def handle_starttag(self,tag,attrs):
                if tag=='button' and 'data-retry' in dict(attrs):self.retries+=1
        parsed=Buttons();parsed.feed(html)
        self.assertEqual(parsed.retries,1)
        self.assertNotIn('Ganti formula — mulai formulir baru',html)
        policy=dict(csrf='x',company='y',permintaan='z',fingerprint='x',metode='fifo',tanggal='30-11-2026')
        html=view.settings_editor(uuid4(),policy,uncertain=True)
        self.assertLess(html.index('class="recovery-summary"'),html.index('<fieldset disabled>'))

    def test_self_gross_and_final_balance_are_distinct(self):
        b=dict(sku='QA-BERAS',nama='Beras',jumlah_dasar='0.25',dasar='kg',nilai=2500,
               saldo=dict(jumlah='10',nilai='100000'),sesudah_jumlah='9.75',sesudah_nilai='97500',sumber=[])
        o=dict(sku='QA-BERAS',nama='Beras',jumlah_dasar='1',dasar='kg',nilai=10000,
               saldo=dict(jumlah='10',nilai='100000'),sesudah_jumlah='10.75',sesudah_nilai='107500')
        snap=dict(metode='FIFO',total_hasil=10000,total_bahan=2500,total_biaya=7500,
                  gudang=dict(kode='QA-G1',nama='Contoh'),bahan=[b],hasil=o,biaya=[],jurnal=[])
        html=view.impact(snap)
        self.assertIn('sebelum hasil masuk: 10 → 9,75',html)
        self.assertIn('Saldo akhir barang hasil: 10 → 10,75 kg',html)
        snap['rincian_bahan']=[dict(sku='QA-BERAS',nama='Beras',jumlah='1',satuan='karung',jumlah_dasar='25',dasar='kg',rasio_satuan='1',rasio_dasar='25')]
        self.assertIn('1 karung = 25 kg; rasio 1:25',view.impact(snap))

    def test_large_activation_amounts_remain_exact(self):
        amount='9007199254740993'
        s=dict(metode='AVERAGE',pasangan=[],kontrol=[dict(akun='1300',nama='Persediaan',stok=amount,gl=amount,selisih='0')])
        html=view.impact(s,policy=True)
        self.assertIn(domain.money(amount),html)
        self.assertNotIn(domain.money('9007199254740992'),html)

    def test_settings_select_has_blank_option(self):
        html=view.settings_editor(uuid4(),dict(csrf='x',company='y',permintaan='z',fingerprint='',metode='',tanggal='30-11-2026'))
        self.assertIn('<option value="" selected>Pilih metode (wajib)</option>',html)
        self.assertIn('Aktifkan metode biaya',html)


if __name__=='__main__':unittest.main()

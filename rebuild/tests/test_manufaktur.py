"""Master formula validation and native-form boundaries, without real data."""
from pathlib import Path
import sys,unittest
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import manufaktur as m,produk
from test_produk import Form,form


def fixture(**changes):
    data=form(permintaan=str(uuid4()),revisi_formula='0',formula_jumlah='1',formula_satuan='kg',formula_catatan='',
        bahan_produk=str(uuid4()),bahan_jumlah='5',bahan_satuan='kg')
    data.update(changes);return data


def parsed(**changes):return m.parameters(m.form_values(fixture(**changes)))


class ManufacturingTests(unittest.TestCase):
    def test_internal_goods_not_forced_to_pretend_purchase(self):
        values=m.form_values(fixture(dijual=[],dibeli=[]))
        result=m.parameters(values)
        self.assertFalse(result[2]['dijual']);self.assertFalse(result[2]['dibeli'])
        with self.assertRaises(produk.IsianTidakValid):produk.parameters(values)
        with self.assertRaises(m.Invalid):parsed(jenis='jasa')

    def test_zero_unknown_and_cost_precision(self):
        result=parsed(bahan_jumlah='0',samping_produk=str(uuid4()),samping_jumlah='',samping_satuan='kg',biaya_akun='5100',biaya_nilai='12,35')
        self.assertEqual(result[3]['bahan'][0]['jumlah'],'0')
        self.assertIsNone(result[3]['hasil_samping'][0]['jumlah'])
        self.assertEqual(result[3]['biaya'],[dict(akun='5100',nilai=1235)])
        self.assertEqual(parsed(biaya_akun='5100',biaya_nilai='0')[3]['biaya'][0]['nilai'],0)
        for changes in (dict(formula_jumlah='0'),dict(bahan_jumlah='0.0000001'),dict(biaya_akun='5100',biaya_nilai='0.001'),dict(biaya_akun='5100',biaya_nilai='')):
            with self.subTest(changes=changes),self.assertRaises(m.Invalid):parsed(**changes)

    def test_unknown_planned_yield_is_null_without_fabricated_quantity(self):
        result=parsed(formula_jumlah='',bahan_jumlah='')
        self.assertIsNone(result[3]['jumlah_hasil']);self.assertIsNone(result[3]['bahan'][0]['jumlah'])
        values=m.formula_values(dict(formula=result[3]))
        self.assertEqual(values['formula_jumlah'],'');self.assertEqual(values['bahan'][0]['jumlah'],'')
        self.assertEqual(values['formula_satuan'],'kg')

    def test_circular_and_same_sku_rows_are_not_a_dag_policy(self):
        ident=str(uuid4())
        result=parsed(bahan_produk=[ident,ident],bahan_jumlah=['5','1'],bahan_satuan=['kg','kg'],samping_produk=ident,samping_satuan='kg',samping_jumlah='0')
        self.assertEqual([r['produk'] for r in result[3]['bahan']],[ident,ident])
        self.assertEqual(result[3]['hasil_samping'][0]['produk'],ident)

    def test_form_shapes_and_control_duplicates(self):
        for changes in (dict(formula_jumlah=['1','2']),dict(company=['a','b']),dict(bahan_produk=['a','b']),dict(asing='x'),dict(bahan_jumlah=1)):
            with self.subTest(changes=changes),self.assertRaises(m.Invalid):m.form_values(fixture(**changes))
        for changes in (dict(permintaan='x'),dict(revisi_formula='-1'),dict(revisi_formula='1e2'),dict(formula_catatan='x\x80'),dict(bahan_produk='x'),dict(bahan_satuan='bad unit')):
            with self.subTest(changes=changes),self.assertRaises(m.Invalid):parsed(**changes)

    def test_no_silent_rounding_and_raw_values_preserved(self):
        values=m.form_values(fixture(formula_jumlah='1,123456',bahan_jumlah='oops',jual='0'))
        with self.assertRaises(m.Invalid):m.parameters(values)
        self.assertEqual(values['bahan'][0]['jumlah'],'oops')
        self.assertEqual(values['formula_jumlah'],'1,123456')
        p=parsed(formula_jumlah='1,123456',bahan_jumlah='1000000000',jual='0,00')
        self.assertEqual(p[3]['jumlah_hasil'],'1.123456');self.assertEqual(p[2]['jual'],'0');self.assertIsNone(p[2]['beli'])

    def test_bounded_maximum_and_optional_empty_rows(self):
        data=fixture(bahan_produk=[str(uuid4())]*20,bahan_jumlah=['1']*20,bahan_satuan=['kg']*20)
        self.assertEqual(len(m.parameters(m.form_values(data))[3]['bahan']),20)
        data.update(bahan_produk=['']*21,bahan_jumlah=['']*21,bahan_satuan=['']*21)
        with self.assertRaises(m.Invalid):m.form_values(data)
        self.assertEqual(parsed(samping_produk='',samping_jumlah='',samping_satuan='')[3]['hasil_samping'],[])

    def test_saved_formula_prefill_never_inherits_request(self):
        raw=parsed(samping_produk=str(uuid4()),samping_satuan='kg',samping_jumlah='',biaya_akun='5100',biaya_nilai='5.25')[3]
        value=m.formula_values(dict(formula=raw))
        self.assertEqual(value['samping'][0]['jumlah'],'');self.assertEqual(value['biaya'][0]['nilai'],'5.25')
        self.assertNotIn('permintaan',value)

    def test_renderer_escapes_formula_and_transport(self):
        from app import manufaktur_tampilan as view
        values=m.form_values(fixture(nama='<unsafe>',formula_catatan='</script><script>alert(1)</script>'))
        html=view.recipe_fields(values,[dict(value=str(uuid4()),label='<evil>',base='kg',units=[])],ident=str(uuid4()))
        self.assertNotIn('<script>alert(1)',html);self.assertIn('&lt;/script&gt;',html);self.assertNotIn('<evil>',html)
        self.assertIn('Belum ada hasil samping',html);self.assertIn('Ditentukan saat konversi aktual',html)
        summary=view.submitted_summary(values)
        self.assertIn('Isian yang sudah dikirim',summary);self.assertIn('&lt;unsafe&gt;',summary)
        self.assertNotIn('<unsafe>',summary);self.assertIn(values['sku'],summary)
        retry=view.uncertain_form('/manufaktur/x',[('nama','<evil>')],str(uuid4()),summary_html=summary)
        self.assertNotIn('<evil>',retry);self.assertIn('type="hidden" name="nama"',retry)


if __name__=='__main__':unittest.main()

"""Nonposting input boundary; no DB, network or application startup."""
import copy,json,sys,unittest
from pathlib import Path
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import penawaran as quote

CUSTOMER='10000000-0000-0000-0000-000000000001'
PRODUCT='20000000-0000-0000-0000-000000000001'
LINE='30000000-0000-0000-0000-000000000001'
def raw():
    return dict(pelanggan=CUSTOMER,tanggal='05-12-2026',jatuh_tempo='',termin='Custom',
        referensi='R-1',harga_termasuk_pajak=False,pesan='Baris pertama\nBaris kedua',
        item=[dict(id=LINE,produk=PRODUCT,produk_revisi='1',deskripsi='Ukuran 5 kg',
            jumlah='5.000000',satuan='kg',harga='100.00',diskon_jenis='persen',diskon='0.00',versi_ppn='')])

class QuoteInputContract(unittest.TestCase):
    def test_canonical_roundtrip_preserves_decimal_text_and_description(self):
        v=quote.normalize_input(raw());self.assertEqual(v['tanggal'],'2026-12-05')
        self.assertEqual((v['item'][0]['jumlah'],v['item'][0]['harga']),('5','100'))
        self.assertEqual(v,quote.normalize_input(json.loads(json.dumps(v))))
        self.assertEqual(v['pesan'],'Baris pertama\nBaris kedua');self.assertEqual(v['item'][0]['deskripsi'],'Ukuran 5 kg')

    def test_quote_does_not_require_due_or_positive_selling_price(self):
        v=raw();v['item'][0]['harga']='0';r=quote.normalize_input(v)
        self.assertEqual(r['jatuh_tempo'],'');self.assertEqual(r['item'][0]['harga'],'0')

    def test_zero_quantity_and_excess_precision_do_not_silently_round(self):
        for field,value in [('jumlah','0'),('jumlah','0.0000001'),('harga','1.005'),('diskon','0.001')]:
            with self.subTest(field=field,value=value):
                v=raw();v['item'][0][field]=value
                with self.assertRaises(quote.Invalid):quote.normalize_input(v)

    def test_nondecimal_and_nonfinite_numbers_rejected(self):
        for value in ('NaN','Infinity','1e3','-1','1,000.00','1.000,00',True,1.5):
            with self.subTest(value=value):
                v=raw();v['item'][0]['harga']=value
                with self.assertRaises(quote.Invalid):quote.normalize_input(v)

    def test_percentage_cannot_exceed_full_discount(self):
        v=raw();v['item'][0]['diskon']='100';self.assertEqual(quote.normalize_input(v)['item'][0]['diskon'],'100')
        v['item'][0]['diskon']='100.01'
        with self.assertRaises(quote.Invalid):quote.normalize_input(v)

    def test_paired_item_fields_cannot_go_missing_or_accept_unknown_totals(self):
        for field in quote.ITEM:
            v=raw();del v['item'][0][field]
            with self.subTest(field=field),self.assertRaises(quote.Invalid):quote.normalize_input(v)
        v=raw();v['item'][0]['total']='1'
        with self.assertRaises(quote.Invalid):quote.normalize_input(v)
        v=raw();v['total']='1'
        with self.assertRaises(quote.Invalid):quote.normalize_input(v)

    def test_duplicate_line_identity_is_rejected_even_for_distinct_products(self):
        v=raw();v['item'].append(copy.deepcopy(v['item'][0]));v['item'][1]['produk']='20000000-0000-0000-0000-000000000002'
        with self.assertRaises(quote.Invalid):quote.normalize_input(v)

    def test_date_errors_identify_the_actual_field(self):
        for value in ('31-02-2026',False,0,None):
            v=raw();v['jatuh_tempo']=value
            with self.subTest(value=value),self.assertRaises(quote.Invalid) as e:quote.normalize_input(v)
            self.assertEqual(e.exception.field,'jatuh_tempo')
        v=raw();v['jatuh_tempo']='04-12-2026'
        with self.assertRaises(quote.Invalid) as e:quote.normalize_input(v)
        self.assertEqual(e.exception.field,'jatuh_tempo')

    def test_boolean_price_mode_and_uuid_types_are_not_coerced(self):
        v=raw();v['harga_termasuk_pajak']='false'
        with self.assertRaises(quote.Invalid):quote.normalize_input(v)
        v=raw();v['pelanggan']=UUID(CUSTOMER)
        with self.assertRaises(quote.Invalid):quote.normalize_input(v)

    def test_reference_controls_rejected_but_message_newlines_preserved(self):
        v=raw();v['referensi']='ref\nberikut'
        with self.assertRaises(quote.Invalid):quote.normalize_input(v)
        v=raw();v['pesan']='a\r\nb';self.assertEqual(quote.normalize_input(v)['pesan'],'a\nb')

if __name__=='__main__':unittest.main()

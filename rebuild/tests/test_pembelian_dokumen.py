import copy
import unittest
from uuid import uuid4
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_dokumen as d


def offer():
    return dict(pemasok=str(uuid4()), tanggal='2026-12-08', berlaku_sampai='',
                nomor_pemasok='', termin='', referensi='', pesan='', item=[dict(
                    id=str(uuid4()), produk='', nama='Mesin model sama', jenis='',
                    merek='', model='', spesifikasi='', deskripsi='', jumlah='2',
                    satuan='unit', harga='50000000')])


class SupplierDocumentInput(unittest.TestCase):
    def test_new_goods_require_no_asset_and_preserve_optional_unknowns(self):
        normalized=d.normalize_input(offer())
        self.assertEqual(d.commercial_totals(normalized)['total_minor'],10000000000)
        self.assertEqual(normalized['item'][0]['jumlah'],'2')
        self.assertEqual(normalized['item'][0]['produk'],'')
        self.assertNotIn('aset',normalized)
        self.assertEqual(normalized['item'][0]['spesifikasi'],'')

    def test_rounding_per_line_uses_decimal_half_up(self):
        raw=offer(); raw['item'][0].update(jumlah='0.5',harga='0.01')
        second=copy.deepcopy(raw['item'][0]);second['id']=str(uuid4());raw['item'].append(second)
        self.assertEqual(d.commercial_totals(d.normalize_input(raw))['item_minor'],[1,1])
        self.assertEqual(d.commercial_totals(d.normalize_input(raw))['total_minor'],2)

    def test_asset_and_early_depreciation_controls_are_rejected(self):
        for field in ('aset','tanggal_mulai','akun_aset','nomor_seri','lokasi'):
            raw=offer();raw['item'][0][field]='belum diketahui'
            with self.subTest(field=field),self.assertRaises(d.Invalid):d.normalize_input(raw)

    def test_duplicate_line_and_invalid_quantity_identify_line(self):
        raw=offer();raw['item'].append(copy.deepcopy(raw['item'][0]))
        with self.assertRaises(d.Invalid)as c:d.normalize_input(raw)
        self.assertEqual(c.exception.field,'item.1.id')
        raw=offer();raw['item'][0]['jumlah']='0'
        with self.assertRaises(d.Invalid)as c:d.normalize_input(raw)
        self.assertEqual(c.exception.field,'item.0.jumlah')

    def test_do_not_mutate_operator_input_on_error(self):
        raw=offer();raw['item'][0]['harga']='1,000.00';before=copy.deepcopy(raw)
        with self.assertRaises(d.Invalid):d.normalize_input(raw)
        self.assertEqual(raw,before)

    def test_decimal_comma_matches_canonical_dot(self):
        raw=offer();raw['item'][0].update(jumlah='1,5',harga='2,50')
        normalized=d.normalize_input(raw)
        self.assertEqual(normalized['item'][0]['jumlah'],'1.5')
        self.assertEqual(normalized['item'][0]['harga'],'2.5')
        self.assertEqual(d.commercial_totals(normalized)['total_minor'],375)

    def test_past_expiry_and_excess_precision_rejected(self):
        raw=offer();raw['berlaku_sampai']='2026-12-07'
        with self.assertRaises(d.Invalid):d.normalize_input(raw)
        for field,value in (('jumlah','1.0000001'),('harga','2.001')):
            raw=offer();raw['item'][0][field]=value
            with self.subTest(field=field),self.assertRaises(d.Invalid):d.normalize_input(raw)

    def test_empty_expiry_requires_text_instead_of_falsy_data(self):
        for value in (False, 0, [], {}, None):
            raw=offer();raw['berlaku_sampai']=value
            with self.subTest(value=value),self.assertRaises(d.Invalid):d.normalize_input(raw)

    def test_independent_offers_can_repeat_model_without_asset_identity(self):
        a,b=offer(),offer();b['pemasok']=a['pemasok']
        x,y=d.normalize_input(a),d.normalize_input(b)
        self.assertEqual(x['item'][0]['nama'],y['item'][0]['nama'])
        self.assertNotEqual(x['item'][0]['id'],y['item'][0]['id'])
        self.assertNotIn('nomor',x)

if __name__=='__main__':unittest.main()

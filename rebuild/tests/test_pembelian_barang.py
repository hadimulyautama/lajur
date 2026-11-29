"""Purchase input/source semantics; PostgreSQL remains the posting authority."""
import sys,unittest
from pathlib import Path
from uuid import uuid4
from datetime import date
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_barang as domain


def values():
    return dict(csrf='fixture',company=str(uuid4()),permintaan=str(uuid4()),asal='',gudang=str(uuid4()),pemasok=str(uuid4()),tanggal='29-11-2026',tanggal_faktur='20-11-2026',jatuh_tempo='25-11-2026',nomor_faktur='001/QA-a',akun_utang='2100',referensi='QA non-PPN',fingerprint='a'*64,produk=str(uuid4()),satuan='kg',jumlah='50,125000',nilai='501250,01')


class InputContract(unittest.TestCase):
    def parse(self,**changes):
        v=values();v.update(changes);return domain.form_values(FormData(v))

    def test_actual_total_value_not_rounded_unit_cost_and_raw_quantity_preserved(self):
        v=self.parse();self.assertEqual(v['items'][0]['jumlah'],'50,125000')
        p=domain.parameters(v);self.assertEqual(p[-1][0]['jumlah'],'50.125');self.assertEqual(p[-1][0]['nilai'],50125001)
        self.assertEqual(p[6],'001/QA-a')

    def test_supplier_invoice_raw_is_preserved_separately_from_normalized_identity(self):
        raw=' 001/QA-a '
        v=self.parse(nomor_faktur=raw)
        self.assertEqual(v['nomor_faktur'],raw);self.assertEqual(domain.parameters(v)[6],raw)
        for bad in ('   ','\x85INV-QA\x85','\nINV-QA'):
            with self.subTest(raw=repr(bad)),self.assertRaises(domain.IsianTidakValid):domain.parameters(self.parse(nomor_faktur=bad))

    def test_due_may_be_overdue_at_recognition_and_unknown_is_not_inferred(self):
        p=domain.parameters(self.parse());self.assertEqual(p[3],date(2026,11,29));self.assertEqual(p[4],date(2026,11,20));self.assertEqual(p[5],date(2026,11,25))
        self.assertIsNone(domain.parameters(self.parse(jatuh_tempo=''))[5])
        with self.assertRaises(domain.IsianTidakValid):domain.parameters(self.parse(jatuh_tempo='19-11-2026'))
        with self.assertRaises(domain.IsianTidakValid):domain.parameters(self.parse(tanggal_faktur='30-11-2026'))

    def test_tax_fee_unitprice_and_authority_injection_are_not_ignored(self):
        for field in ('ppn','versi_pajak','mode_pajak','kredit_ppn','harga','ongkir','potongan_header','pengguna_id','jurnal_id','nilai_persediaan'):
            v=values();v[field]='1'
            with self.subTest(field=field),self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData(v))

    def test_duplicate_headers_misaligned_items_and_duplicate_product_rejected(self):
        for field in domain.FIELDS:
            v=values()
            with self.subTest(field=field),self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData([*v.items(),(field,v[field])]))
        v=values()
        with self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData([*v.items(),('jumlah','2')]))
        repeated=[*v.items(),*((k,v[k]) for k in domain.ITEM_FIELDS)]
        with self.assertRaises(domain.IsianTidakValid):domain.parameters(domain.form_values(FormData(repeated)))

    def test_twenty_items_fit_existing96_control_boundary_and_document_cap(self):
        v=values();head=[(k,v[k]) for k in domain.FIELDS];rows=[]
        for index in range(20):rows.extend([('produk',str(uuid4())),('satuan','kg'),('jumlah','1'),('nilai','1,00')])
        parsed=domain.form_values(FormData([*head,*rows,('aksi','hitung')]))
        self.assertEqual(len(head)+len(rows)+1,94);self.assertEqual(len(domain.parameters(parsed)[-1]),20)
        for row in parsed['items']:row['nilai']='1000000000000'
        with self.assertRaises(domain.IsianTidakValid):domain.parameters(parsed)

    def test_correction_and_delete_are_separate_allowlisted_protocols(self):
        v=values();corr={k:v.get(k,'') for k in domain.CORRECTION_FIELDS};corr['sumber']=str(uuid4())
        rows=[(k,v[k]) for k in domain.ITEM_FIELDS]
        parsed=domain.correction_form_values(FormData([*corr.items(),*rows]))
        self.assertEqual(str(domain.correction_parameters(parsed)[0]),corr['sumber'])
        for field in ('gudang','pemasok','tanggal','akun_utang','nomor_faktur','ppn'):
            with self.subTest(field=field),self.assertRaises(domain.IsianTidakValid):domain.correction_form_values(FormData([*corr.items(),*rows,(field,'forged')]))
        self.assertNotIn('items',domain.deletion_form_values(FormData(corr)))
        with self.assertRaises(domain.IsianTidakValid):domain.deletion_form_values(FormData([*corr.items(),*rows]))
        with self.assertRaises(domain.IsianTidakValid):self.parse(asal=str(uuid4()))

    def test_missing_fingerprint_never_reaches_posting_adapters(self):
        class Never:
            def execute(self,*args):raise AssertionError('Invalid request must not query database')
        v=self.parse();v['fingerprint']=''
        with self.assertRaises(domain.IsianTidakValid):domain.store(Never(),uuid4(),v)
        cv=dict(csrf='x',company=str(uuid4()),permintaan=str(uuid4()),sumber=str(uuid4()),referensi='',fingerprint='')
        for fn in (domain.store_correction,domain.store_deletion):
            with self.subTest(function=fn.__name__),self.assertRaises(domain.IsianTidakValid):fn(Never(),uuid4(),cv)

    def test_bad_identity_dates_quantity_or_zero_value_rejected(self):
        for field,value in [('pemasok','bad'),('gudang','bad'),('tanggal','2026-11-29'),('nomor_faktur',''),('akun_utang',''),('jumlah','0.0000001'),('nilai','0')]:
            with self.subTest(field=field),self.assertRaises(domain.IsianTidakValid):domain.parameters(self.parse(**{field:value}))


if __name__=='__main__':unittest.main()

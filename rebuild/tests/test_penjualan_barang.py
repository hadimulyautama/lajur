"""Unwired input contract: exact unit-price money, authority boundaries and cancellation inputs."""
import sys,unittest
from pathlib import Path
from uuid import uuid4
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import penjualan_barang as domain


def entry():
    return dict(csrf='QA',company=str(uuid4()),permintaan=str(uuid4()),gudang=str(uuid4()),pelanggan=str(uuid4()),
        tanggal='29-11-2026',jatuh_tempo='30-11-2026',akun_piutang='1200',referensi='QA no VAT',fingerprint='',
        produk=str(uuid4()),satuan='kg',jumlah='0,5',harga='0,01',pendapatan='4100')


class InputContract(unittest.TestCase):
    def parse(self,**changes):
        values=entry();values.update(changes)
        return domain.form_values(FormData(values))

    def test_half_sen_is_one_sen_but_less_than_half_sen_rejected_before_snapshot(self):
        self.assertEqual(domain.parameters(self.parse())['total'],1)
        for quantity in ('0,499999','0,000001'):
            with self.subTest(quantity=quantity),self.assertRaises(domain.IsianTidakValid):
                domain.parameters(self.parse(jumlah=quantity))

    def test_unit_price_multiplies_entered_quantity_without_changing_unit_to_base(self):
        p=domain.parameters(self.parse(jumlah='2,000001',satuan='karung',harga='15000,25'))
        row=p['item'][0];self.assertEqual(row['jumlah'],'2.000001');self.assertEqual(row['satuan'],'karung')
        self.assertEqual(row['harga'],'15000.25');self.assertEqual(row['nilai'],3000052)

    def test_twenty_lines_round_independently_not_after_total_and_fit_bounded_parser(self):
        values=entry();head=[(k,values[k]) for k in domain.FIELDS];rows=[]
        for i in range(20):
            rows.extend([('produk',str(uuid4())),('satuan','kg'),('jumlah','0,5'),('harga','0,01'),('pendapatan','4100')])
        parsed=domain.form_values(FormData([*head,*rows,('aksi','hitung')]))
        self.assertEqual(domain.parameters(parsed)['total'],20)
        self.assertEqual(len(head)+len(rows)+1,domain.MAX_CONTROLS)
        self.assertEqual(domain.MAX_CONTROLS,111)

    def test_hpp_stock_policy_tax_and_journal_authority_injection_rejected(self):
        for field in ('hpp','saldo','nilai','metode_hpp','akun_hpp','akun_persediaan','ppn','versi_ppn','jurnal_id','pengguna_id','tanggal_penyerahan','asal'):
            values=entry();values[field]='1'
            with self.subTest(field=field),self.assertRaises(domain.IsianTidakValid):
                domain.form_values(FormData(values))

    def test_duplicated_header_misaligned_columns_and_duplicate_sku_rejected(self):
        values=entry()
        for field in domain.FIELDS:
            with self.subTest(field=field),self.assertRaises(domain.IsianTidakValid):
                domain.form_values(FormData([*values.items(),(field,values[field])]))
        with self.assertRaises(domain.IsianTidakValid):
            domain.form_values(FormData([*values.items(),('jumlah','2')]))
        parsed=domain.form_values(FormData([*values.items(),*((k,values[k]) for k in domain.ITEM_FIELDS)]))
        with self.assertRaises(domain.IsianTidakValid):domain.parameters(parsed)

    def test_dates_explicit_and_reference_controls_not_silently_stripped(self):
        self.assertIsNone(domain.parameters(self.parse(jatuh_tempo=''))['jatuh_tempo'])
        for changes in ({'tanggal':'2026-11-29'},{'tanggal':'31-11-2026'},{'jatuh_tempo':'28-11-2026'},
                        {'referensi':'QA\x85bad'},{'referensi':'bad\nreference'}):
            with self.subTest(changes=changes),self.assertRaises(domain.IsianTidakValid):domain.parameters(self.parse(**changes))

    def test_revenue_cap_is_checked_without_inventing_hpp_and_zero_sale_not_allowed(self):
        self.assertEqual(domain.parameters(self.parse(jumlah='1',harga='1000000000000'))['total'],domain.MAX_MINOR)
        for changes in ({'jumlah':'2','harga':'1000000000000'},{'harga':'0'},{'harga':'1e3'},{'jumlah':'0.0000001'},
                        {'harga':'NaN'},{'jumlah':'-1'},{'pendapatan':''},{'akun_piutang':''}):
            with self.subTest(changes=changes),self.assertRaises(domain.IsianTidakValid):domain.parameters(self.parse(**changes))

    def test_unknown_action_and_extra_item_are_not_accepted(self):
        with self.assertRaises(domain.IsianTidakValid):self.parse(aksi='hapus')
        values=entry();head=[(k,values[k]) for k in domain.FIELDS];rows=[]
        for i in range(21):rows.extend((k,str(uuid4()) if k=='produk' else values[k]) for k in domain.ITEM_FIELDS)
        with self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData([*head,*rows]))


if __name__=='__main__':unittest.main()

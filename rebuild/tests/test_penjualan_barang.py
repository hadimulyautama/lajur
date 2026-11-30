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


class PostedContract(unittest.TestCase):
    def parsed(self,**changes):
        values=entry();values.update(changes)
        return domain.form_values(FormData(values))

    def test_explicit_due_is_required_only_by_posting_contract_without_silent_default(self):
        values=self.parsed(jatuh_tempo='')
        self.assertIsNone(domain.parameters(values)['jatuh_tempo'])
        with self.assertRaisesRegex(domain.IsianTidakValid,'jatuh tempo'):
            domain.posted_parameters(values)
        self.assertEqual(values['jatuh_tempo'],'')

    def test_generic_parser_does_not_enable_multiple_stock_posting_rows(self):
        values=entry();second=dict(values,produk=str(uuid4()))
        parsed=domain.form_values(FormData([*values.items(),*((k,second[k]) for k in domain.ITEM_FIELDS)]))
        self.assertEqual(len(domain.parameters(parsed)['item']),2)
        with self.assertRaisesRegex(domain.IsianTidakValid,'tepat satu'):
            domain.posted_parameters(parsed)

    def test_preview_sends_sale_inputs_without_trusting_client_value_or_hpp(self):
        from unittest.mock import MagicMock
        conn=MagicMock();ident=uuid4();values=self.parsed(jumlah='5',harga='20000')
        conn.execute.return_value.fetchone.return_value=({'total':10000000},'a'*64)
        self.assertEqual(domain.preview(conn,ident,values),({'total':10000000},'a'*64))
        sql,args=conn.execute.call_args.args
        self.assertIn('snapshot_faktur_barang31',sql);self.assertEqual(args[0],ident)
        row=args[-1].obj[0]
        self.assertEqual(set(row),set(domain.ITEM_FIELDS))
        self.assertEqual((row['jumlah'],row['harga']),('5','20000'))
        self.assertNotIn('nilai',row);self.assertNotIn('hpp',row)

    def test_store_preserves_request_and_fingerprint_for_exactly_once_server_contract(self):
        from unittest.mock import MagicMock
        from uuid import UUID
        conn=MagicMock();ident=uuid4();values=self.parsed(fingerprint='b'*64)
        conn.execute.return_value.fetchone.return_value=(ident,)
        self.assertEqual(domain.store(conn,ident,values),ident)
        sql,args=conn.execute.call_args.args
        self.assertIn('simpan_faktur_barang31',sql)
        self.assertEqual(args[:3],(ident,UUID(values['permintaan']),'b'*64))
        self.assertEqual(len(args),10)

    def test_invalid_or_missing_fingerprint_never_calls_writer(self):
        from unittest.mock import MagicMock
        for fp in ('','C'*64,'c'*63):
            with self.subTest(fp=fp):
                conn=MagicMock()
                with self.assertRaises(domain.IsianTidakValid):domain.store(conn,uuid4(),self.parsed(fingerprint=fp))
                conn.execute.assert_not_called()


if __name__=='__main__':unittest.main()

"""Untrusted input regressions for sales, without a database or app startup."""
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import penjualan_kontrak47 as sales

CUSTOMER = '10000000-0000-0000-0000-000000000001'
PRODUCT = '20000000-0000-0000-0000-000000000001'
ITEM = '30000000-0000-0000-0000-000000000001'
WAREHOUSE = '40000000-0000-0000-0000-000000000001'
SHIPMENT = '50000000-0000-0000-0000-000000000001'
FUND = '60000000-0000-0000-0000-000000000001'
VERSION = '70000000-0000-0000-0000-000000000001'


def invoice():
    return dict(pelanggan=CUSTOMER, tanggal='06-12-2026', jatuh_tempo='06-01-2027',
        termin='30 hari', referensi='Pesanan pelanggan', harga_termasuk_pajak=False, pesan='',
        item=[dict(id=ITEM, produk=PRODUCT, produk_revisi='1', deskripsi='Kemasan 25 kg',
                   jumlah='60', satuan='karung', harga='400000', diskon_jenis='persen',
                   diskon='0', versi_ppn='')],
        mode='langsung', gudang=WAREHOUSE, akun_piutang='1201',
        akun_pendapatan=[dict(item=ITEM, akun='4101')], sumber=[], alokasi_dp=[],
        alasan_penyesuaian='', tanggal_pajak='06-12-2026', kejadian_pajak='penyerahan')


def linked():
    value = invoice(); value.update(mode='dari_pengiriman', gudang='', tanggal_pajak='', kejadian_pajak='',
                                    sumber=[dict(item=ITEM, pengiriman=SHIPMENT, jumlah='60')])
    return value


def receipt():
    return dict(tanggal='06-12-2026', rekening='1101', jumlah='30000', referensi='',
                alokasi_item=[dict(item=ITEM, jumlah='30000')])


class SalesAllocationInput(unittest.TestCase):
    def test_allocation_has_no_new_cash_or_bank_input(self):
        raw = dict(tanggal='06-12-2026', referensi='', alokasi_item=[dict(item=ITEM, jumlah='30000')])
        self.assertEqual(sales.normalize_allocation(raw), dict(tanggal='2026-12-06', referensi='', alokasi_item=raw['alokasi_item']))
        raw['rekening'] = '1101'
        with self.assertRaises(sales.Invalid): sales.normalize_allocation(raw)

    def test_repeated_target_and_cumulative_limit_rejected(self):
        raw = dict(tanggal='06-12-2026', referensi='', alokasi_item=[dict(item=ITEM, jumlah='30000')]*2)
        with self.assertRaises(sales.Invalid): sales.normalize_allocation(raw)
        raw['alokasi_item'] = [dict(item=ITEM, jumlah='999999999999'), dict(item=PRODUCT, jumlah='2')]
        with self.assertRaises(sales.Invalid): sales.normalize_allocation(raw)


class SalesInput(unittest.TestCase):
    def test_commercial_fields_and_account_mapping_preserved(self):
        raw = invoice(); before = copy.deepcopy(raw)
        value = sales.normalize_invoice(raw)
        self.assertEqual(raw, before)
        self.assertEqual(value['tanggal'], '2026-12-06')
        self.assertEqual(value['item'][0]['deskripsi'], 'Kemasan 25 kg')
        self.assertEqual(value['akun_pendapatan'], [dict(item=ITEM, akun='4101')])
        self.assertEqual(value, sales.normalize_invoice(value))

    def test_linked_invoice_retains_exact_version_and_requires_each_source(self):
        value = sales.normalize_invoice(linked())
        self.assertEqual(value['sumber'][0]['pengiriman'], SHIPMENT)
        for change in ({'sumber': []}, {'gudang': WAREHOUSE}):
            raw = linked(); raw.update(change)
            with self.subTest(change=change), self.assertRaises(sales.Invalid):
                sales.normalize_invoice(raw)

    def test_source_and_commercial_quantity_cannot_diverge(self):
        raw = linked(); raw['sumber'][0]['jumlah'] = '59.999999'
        with self.assertRaises(sales.Invalid) as error: sales.normalize_invoice(raw)
        self.assertEqual(error.exception.field, 'sumber')

    def test_new_invoice_cannot_consume_delivery_quota(self):
        raw = invoice(); raw['sumber'] = linked()['sumber']
        with self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)

    def test_no_browser_financial_or_identity_override_accepted(self):
        for name in ('jurnal', 'hpp', 'total', 'ppn_minor', 'pelaku', 'prinsipal', 'perusahaan_id'):
            raw = invoice(); raw[name] = '1'
            with self.subTest(name=name), self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)
        raw = invoice(); raw['item'][0]['hpp'] = '0'
        with self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)

    def test_accounts_must_match_all_items_once(self):
        for entries in ([], [dict(item=PRODUCT, akun='4101')],
                        [dict(item=ITEM, akun='4101'), dict(item=ITEM, akun='4102')]):
            raw = invoice(); raw['akun_pendapatan'] = entries
            with self.subTest(entries=entries), self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)

    def test_advance_source_and_version_are_distinct_frozen_inputs(self):
        raw = linked(); raw['alokasi_dp'] = [dict(sumber=FUND, versi=VERSION, item=ITEM, jumlah='500000')]
        result = sales.normalize_invoice(raw)
        self.assertEqual(result['alokasi_dp'][0], raw['alokasi_dp'][0])
        raw['alokasi_dp'].append(copy.deepcopy(raw['alokasi_dp'][0]))
        with self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)

    def test_due_date_required_and_cutoff_not_rewritten_by_input(self):
        for due in ('', '05-12-2026'):
            raw = invoice(); raw['jatuh_tempo'] = due
            with self.subTest(due=due), self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)
        raw = linked(); raw['tanggal'] = '02-01-2027'
        self.assertEqual(sales.normalize_invoice(raw)['tanggal_pajak'], '')

    def test_early_tax_point_is_not_silently_changed_to_delivery(self):
        raw = invoice(); raw['tanggal_pajak'] = '05-12-2026'
        with self.assertRaises(sales.Invalid) as error: sales.normalize_invoice(raw)
        self.assertEqual(error.exception.field, 'tanggal_pajak')

    def test_price_adjustment_is_explicit_and_dated(self):
        raw = linked(); raw.update(tanggal_pajak='06-12-2026', kejadian_pajak='perubahan_harga')
        with self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)
        raw['alasan_penyesuaian'] = 'Harga baru disepakati hari ini'
        self.assertEqual(sales.normalize_invoice(raw)['kejadian_pajak'], 'perubahan_harga')
        raw['tanggal_pajak'] = '05-12-2026'
        with self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)

    def test_receipt_attribution_exact_decimal_sum_without_redistribution(self):
        raw = receipt(); raw['jumlah'] = '0.03'
        raw['alokasi_item'] = [dict(item=ITEM, jumlah='0.01'), dict(item=PRODUCT, jumlah='0.02')]
        self.assertEqual(sales.normalize_receipt(raw)['alokasi_item'], raw['alokasi_item'])
        raw['alokasi_item'][0]['jumlah'] = '0.02'
        with self.assertRaises(sales.Invalid): sales.normalize_receipt(raw)

    def test_zero_float_and_extra_decimals_cannot_be_receipts(self):
        for amount in ('0', '1.001', 1, 0.1, True, 'NaN', '1e2', '-1'):
            raw = receipt(); raw['jumlah'] = amount
            with self.subTest(amount=amount), self.assertRaises(sales.Invalid): sales.normalize_receipt(raw)

    def test_duplicate_attribution_rejected(self):
        raw = receipt(); raw['alokasi_item'].append(copy.deepcopy(raw['alokasi_item'][0]))
        raw['jumlah'] = '60000'
        with self.assertRaises(sales.Invalid): sales.normalize_receipt(raw)

    def test_advance_cash_is_gross_and_needs_liability_account(self):
        raw = receipt(); raw.update(jumlah='333000', akun_uang_muka='2105',
                                    alokasi_item=[dict(item=ITEM, jumlah='333000')])
        self.assertEqual(sales.normalize_advance(raw)['jumlah'], '333000')
        raw['akun_uang_muka'] = raw['rekening']
        with self.assertRaises(sales.Invalid): sales.normalize_advance(raw)

    def test_return_uses_source_identity_not_browser_cost_or_refund(self):
        raw = dict(tanggal='06-12-2026', alasan='Barang dikembalikan', akun_kredit='2106', referensi_pajak='', tanggal_pajak='', dokumen_pajak_sah=False,
                   item=[dict(sumber=SHIPMENT, jumlah='0.000001', gudang=WAREHOUSE, kondisi='layak_jual')])
        self.assertEqual(sales.normalize_return(raw)['item'][0]['jumlah'], '0.000001')
        for key in ('hpp', 'harga_beli', 'refund'):
            bad = copy.deepcopy(raw); bad['item'][0][key] = '1'
            with self.subTest(key=key), self.assertRaises(sales.Invalid): sales.normalize_return(bad)
        raw['item'][0]['jumlah'] = '0.0000001'
        with self.assertRaises(sales.Invalid): sales.normalize_return(raw)

    def test_damaged_return_cannot_enter_saleable_pool(self):
        raw = dict(tanggal='06-12-2026', alasan='Rusak', akun_kredit='2106', referensi_pajak='', tanggal_pajak='', dokumen_pajak_sah=False,
                   item=[dict(sumber=SHIPMENT, jumlah='1', gudang=WAREHOUSE, kondisi='rusak')])
        with self.assertRaises(sales.Invalid) as error: sales.normalize_return(raw)
        self.assertEqual(error.exception.field, 'kondisi')

    def test_refund_has_frozen_liability_reference_and_no_free_journal(self):
        raw = dict(tanggal='06-12-2026', sumber=FUND, versi=VERSION, rekening='1101', jumlah='100', referensi='')
        self.assertEqual(sales.normalize_refund(raw)['versi'], VERSION)
        raw['akun_debit'] = '2106'
        with self.assertRaises(sales.Invalid): sales.normalize_refund(raw)

    def test_unpaid_return_does_not_require_an_unused_credit_account(self):
        raw = dict(tanggal='06-12-2026', alasan='Kembali sebelum lunas', akun_kredit='', referensi_pajak='', tanggal_pajak='', dokumen_pajak_sah=False,
                   item=[dict(sumber=SHIPMENT, jumlah='1', gudang=WAREHOUSE, kondisi='layak_jual')])
        self.assertEqual(sales.normalize_return(raw)['akun_kredit'], '')

    def test_one_advance_can_cover_distinct_items_without_moving_prior_attribution(self):
        raw = linked(); second = copy.deepcopy(raw['item'][0]); second['id'] = VERSION
        raw['item'].append(second)
        raw['akun_pendapatan'].append(dict(item=VERSION, akun='4101'))
        raw['sumber'].append(dict(item=VERSION, pengiriman=PRODUCT, jumlah='60'))
        raw['alokasi_dp'] = [dict(sumber=FUND, versi=VERSION, item=ITEM, jumlah='100'),
                             dict(sumber=FUND, versi=VERSION, item=VERSION, jumlah='200')]
        self.assertEqual(sales.normalize_invoice(raw)['alokasi_dp'], raw['alokasi_dp'])
        raw['alokasi_dp'][1]['versi'] = CUSTOMER
        with self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)

    def test_advance_attribution_has_no_invoice_dependency(self):
        raw = receipt(); raw['akun_uang_muka'] = '2105'
        self.assertEqual(sales.normalize_advance(raw)['alokasi_item'][0]['item'], ITEM)
        raw['tagihan'] = VERSION
        with self.assertRaises(sales.Invalid): sales.normalize_advance(raw)

    def test_malformed_discount_enum_is_validation_error(self):
        raw = invoice(); raw['item'][0]['diskon_jenis'] = []
        with self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)

    def test_tax_return_statement_is_explicit_without_claiming_external_verification(self):
        raw = dict(tanggal='06-12-2026', alasan='Kembali', akun_kredit='', referensi_pajak='NR-1',
                   tanggal_pajak='06-12-2026', dokumen_pajak_sah=True,
                   item=[dict(sumber=SHIPMENT, jumlah='1', gudang=WAREHOUSE, kondisi='layak_jual')])
        self.assertTrue(sales.normalize_return(raw)['dokumen_pajak_sah'])
        raw['tanggal_pajak'] = '07-12-2026'
        with self.assertRaises(sales.Invalid): sales.normalize_return(raw)
        raw['tanggal_pajak'] = ''; raw['referensi_pajak'] = ''
        with self.assertRaises(sales.Invalid): sales.normalize_return(raw)
        raw['dokumen_pajak_sah'] = 'true'
        with self.assertRaises(sales.Invalid): sales.normalize_return(raw)

    def test_malformed_nested_mode_is_validation_error(self):
        for field in ('mode', 'kejadian_pajak'):
            raw = invoice(); raw[field] = []
            with self.subTest(field=field), self.assertRaises(sales.Invalid): sales.normalize_invoice(raw)


if __name__ == '__main__': unittest.main()

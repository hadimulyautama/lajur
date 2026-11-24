"""Kontrak formulir Produk/Satuan, tanpa memerlukan database atau data asli."""
from decimal import Decimal
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import produk


class Form(dict):
    """Antarmuka getlist pada form HTML, termasuk baris konversi berulang."""
    def getlist(self, name):
        value = self.get(name, [])
        return value if isinstance(value, list) else [value]


def form(**overrides):
    fields = Form(sku='UJI-25', nama='Produk uji', kategori='Contoh', jenis='barang',
                  deskripsi='', dasar='kg', aktif='1', dijual='1')
    fields.update(overrides)
    return fields


def parsed(**overrides):
    return produk.parameters(produk.form_values(form(**overrides)))


class KontrakProdukTests(unittest.TestCase):
    def test_harga_opsional_tidak_menentukan_di_sisi_mana_produk_dipakai(self):
        self.assertEqual(parsed()[6:12], (True, False, None, None, None, None))
        self.assertEqual(parsed(akun_jual='4100')[6:12], (True, False, None, None, '4100', None))
        self.assertEqual(parsed(dibeli='1', jual='0', beli='')[6:10],
                         (True, True, Decimal(0), None))
        self.assertEqual(parsed(dijual=[], dibeli='1', beli='0,00')[6:10],
                         (False, True, None, Decimal('0.00')))
        self.assertEqual(parsed(dibeli='1', jual='12,35', beli='0.01')[8:10],
                         (Decimal('12.35'), Decimal('0.01')))
        self.assertEqual(parsed(jenis='jasa', dasar='jam', jual='5')[2], 'jasa')

    def test_sisi_nonaktif_menolak_isian_dan_pemetaan(self):
        for changes in ({'dijual': []}, {'beli': '0'}, {'akun_beli': '5100'},
                        {'dijual': [], 'dibeli': '1', 'akun_jual': '4100'},
                        {'dijual': 'false'}, {'dijual': ['1', '1']},
                        {'akun_jual': 'bukan kode akun'}):
            with self.subTest(changes=changes), self.assertRaises(produk.IsianTidakValid):
                parsed(**changes)

    def test_tidak_membulatkan_atau_menerima_float(self):
        self.assertEqual(produk.angka('9999999999999999,99', uang=True), Decimal('9999999999999999.99'))
        for value in ('0.001', '10000000000000000', '-1', '1e2', '12.500,00',
                      'Infinity', 'NaN', True, 12.3):
            with self.subTest(value=value), self.assertRaises(produk.IsianTidakValid):
                produk.angka(value, uang=True)
        self.assertEqual(produk.angka('0,000001'), Decimal('0.000001'))
        for value in ('0.0000001', '1000000000.000001', '0', '-2', '1e3', 1.0):
            with self.subTest(value=value), self.assertRaises(produk.IsianTidakValid):
                produk.angka(value)

    def test_rasio_karung_eksplisit_per_sku(self):
        first = parsed(satuan_alt='karung', qty_satuan='1', qty_dasar='25')
        second = parsed(sku='UJI-10', satuan_alt='karung', qty_satuan='1', qty_dasar='10')
        self.assertEqual(first[-1], [{'satuan': 'karung', 'qty_satuan': '1', 'qty_dasar': '25'}])
        self.assertEqual(second[-1][0]['qty_dasar'], '10')
        row = first[-1][0]
        total = 2 * Decimal(row['qty_dasar']) / Decimal(row['qty_satuan']) + Decimal('0.125')
        self.assertEqual(total, Decimal('50.125'))
        self.assertEqual(parsed(sku='TANPA-RASIO')[-1], [])

    def test_baris_ulang_bukan_dasar_tidak_boleh_inkomplet_atau_ganda(self):
        for changes in (
            dict(satuan_alt='kg', qty_satuan='1', qty_dasar='25'),
            dict(satuan_alt='karung', qty_satuan='1', qty_dasar=''),
            dict(satuan_alt=['karung', 'karung'], qty_satuan=['1', '1'], qty_dasar=['25', '40']),
            dict(satuan_alt=['karung', 'g'], qty_satuan=['1'], qty_dasar=['25', '1']),
            dict(satuan_alt='', qty_satuan='2', qty_dasar='1'),
            dict(satuan_alt='karung basah', qty_satuan='2', qty_dasar='1'),
            dict(satuan_alt=['karung'] * 21, qty_satuan=['1'] * 21, qty_dasar=['25'] * 21)
        ):
            with self.subTest(changes=changes), self.assertRaises(produk.IsianTidakValid):
                parsed(**changes)
        self.assertEqual(parsed(satuan_alt=['karung', ''], qty_satuan=['1', ''], qty_dasar=['25', ''])[-1],
                         [{'satuan': 'karung', 'qty_satuan': '1', 'qty_dasar': '25'}])

    def test_gagal_validasi_menyisakan_nilai_form_asli(self):
        values = produk.form_values(form(jual='salah', satuan_alt='karung', qty_satuan='1', qty_dasar='25,125'))
        with self.assertRaises(produk.IsianTidakValid):
            produk.parameters(values)
        self.assertEqual(values['jual'], 'salah')
        self.assertEqual(values['konversi'][0]['qty_dasar'], '25,125')
        self.assertEqual(values['sku'], 'UJI-25')

    def test_periksa_identitas_produk_dan_status(self):
        for changes in (dict(sku='  '), dict(nama='x' * 161), dict(jenis='lainnya'), dict(aktif='true'),
                        dict(dasar='kg gram'), dict(sku='K\x7fG'), dict(sku=['abc', 'def'])):
            with self.subTest(changes=changes), self.assertRaises(produk.IsianTidakValid):
                parsed(**changes)
        args = parsed(aktif='0')
        self.assertIs(args[-2], False)
        self.assertEqual(args[0], 'UJI-25')


if __name__ == '__main__':
    unittest.main()

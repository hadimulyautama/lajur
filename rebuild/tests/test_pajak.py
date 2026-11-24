"""Kontrak katalog PPN. Angka contoh menguji representasi, bukan tarif perusahaan."""
from datetime import date
from decimal import Decimal
from pathlib import Path
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import pajak


class Form(dict):
    def getlist(self, name):
        value = self.get(name, [])
        return value if isinstance(value, list) else [value]


def form(**changes):
    values = Form(kode='PPN-01', nama='Aturan uji', arah='jual', mulai='2028-02-29',
                  sampai='', perlakuan='terutang', tarif='5,125001', metode='nilai_lain',
                  pembilang='2', penyebut='3', akun='', referensi='https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021',
                  pasal='Pasal 1 ayat (2)')
    values.update(changes)
    return values


def parsed(**changes):
    return pajak.parameters(pajak.form_values(form(**changes)))


class KontrakPajak(unittest.TestCase):
    def test_dua_arah_satu_rasio_dan_tarif_nominal_tetap_terpisah(self):
        params = parsed(akun='2101')
        self.assertEqual(params, ('PPN-01', 'Aturan uji', 'jual', date(2028, 2, 29), None,
                                  'terutang', Decimal('5.125001'), 'nilai_lain', 2, 3, '2101',
                                  'https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021',
                                  'Pasal 1 ayat (2)', False))
        buy = parsed(arah='beli', metode='umum', pembilang='1', penyebut='1', akun='1201')
        self.assertEqual((buy[2], buy[7:11]), ('beli', ('umum', 1, 1, '1201')))

    def test_enam_perlakuan_tetap_berbeda_tanpa_menganggap_kosong_nol(self):
        self.assertEqual(parsed()[5], 'terutang')
        self.assertEqual(parsed(perlakuan='nol', tarif='0,00')[5:7], ('nol', Decimal('0.00')))
        for treatment, method in (
            ('dibebaskan', 'tidak_berlaku'), ('tidak_dipungut', 'tidak_berlaku'),
            ('bukan_objek', 'tidak_berlaku'), ('belum_ditetapkan', 'belum_ditetapkan'),
        ):
            with self.subTest(treatment=treatment):
                values = parsed(perlakuan=treatment, metode=method, tarif='', pembilang='', penyebut='')
                self.assertEqual(values[5:11], (treatment, None, method, None, None, None))
                for extra in (dict(tarif='0'), dict(pembilang='1'), dict(penyebut='1'), dict(akun='1201')):
                    fields = dict(perlakuan=treatment, metode=method, tarif='', pembilang='', penyebut='')
                    with self.assertRaises(pajak.IsianTidakValid):
                        parsed(**{**fields, **extra})

    def test_khusus_referensi_saja(self):
        for treatment, rate in [('terutang', '1.25'), ('nol', '0')]:
            fields = dict(perlakuan=treatment, tarif=rate, metode='khusus', pembilang='', penyebut='')
            self.assertEqual(parsed(**fields)[6:11], (Decimal(rate), 'khusus', None, None, None))
            for extra in (dict(akun='2101'), dict(pembilang='1', penyebut='1')):
                with self.subTest(extra=extra), self.assertRaises(pajak.IsianTidakValid):
                    parsed(**{**fields, **extra})

    def test_tolak_pasangan_perlakuan_metode_salah(self):
        invalid = [('terutang', 'belum_ditetapkan'), ('nol', 'tidak_berlaku'),
                   ('dibebaskan', 'umum'), ('tidak_dipungut', 'khusus'),
                   ('bukan_objek', 'belum_ditetapkan'), ('belum_ditetapkan', 'tidak_berlaku')]
        for treatment, method in invalid:
            with self.subTest(treatment=treatment, method=method), self.assertRaises(pajak.IsianTidakValid):
                parsed(perlakuan=treatment, metode=method)

    def test_nominal_dan_faktor_dibatasi_tanpa_membulatkan(self):
        self.assertEqual(parsed(tarif='0.000001')[6], Decimal('0.000001'))
        self.assertEqual(parsed(tarif='100')[6], Decimal('100'))
        self.assertEqual(parsed(pembilang='1000000000', penyebut='999999999')[8:10],
                         (1000000000, 999999999))
        for value in ('', '0', '-0.1', '0.1234567', '100.000001', '1e1', '1,000.50', 'nan', 'inf', 0.5):
            with self.subTest(value=value), self.assertRaises(pajak.IsianTidakValid):
                parsed(tarif=value)
        for value in ('', '-2', '0', '1000000001', '2.0', '2e2', False):
            with self.subTest(value=value), self.assertRaises(pajak.IsianTidakValid):
                parsed(pembilang=value)
        for fields in [dict(perlakuan='nol', tarif='0.1'), dict(penyebut='0'),
                       dict(metode='umum', pembilang='2', penyebut='2')]:
            with self.assertRaises(pajak.IsianTidakValid):
                parsed(**fields)

    def test_tanggal_kalender_dan_rentang_inklusif(self):
        self.assertEqual(parsed(sampai='2028-02-29')[3:5], (date(2028, 2, 29), date(2028, 2, 29)))
        for fields in (dict(mulai='2027-02-29'), dict(mulai='20280229'), dict(mulai='2026-W21-2'),
                       dict(mulai=''), dict(sampai='2028-02-28'), dict(sampai='infinity')):
            with self.subTest(fields=fields), self.assertRaises(pajak.IsianTidakValid):
                parsed(**fields)

    def test_referensi_hanya_dokumen_jdih_https_dan_pasal(self):
        host = 'jdih.kemenkeu.go.id'
        for prefix in ('https://' + host, 'https://www.' + host):
            for suffix in ('', '/summary', '/overview', '/files'):
                url = prefix + '/dok/pmk-53-tahun-2025' + suffix
                self.assertEqual(parsed(referensi=url)[11], url)
        for url in ('https://example.test/dok/uu-1', 'http://' + host + '/dok/uu-1',
                    'https://' + host + '.example.test/dok/uu-1', 'https://nama@' + host + '/dok/uu-1',
                    'https://' + host + ':443/dok/uu-1', 'https://' + host + '/dok/uu-1?ke=lain',
                    'https://' + host + '/dok/uu-1#bagian', 'https://' + host + '/dok/../arsip',
                    'https://' + host + '/dok/uu%2f1', 'https://' + host + '/dok/uu-1/halaman-lain',
                    'https://' + host + '/dok/' + 'a' * 512, ''):
            with self.subTest(url=url), self.assertRaises(pajak.IsianTidakValid):
                parsed(referensi=url)
        for citation in (' ', 'x' * 241):
            with self.subTest(citation=citation), self.assertRaises(pajak.IsianTidakValid):
                parsed(pasal=citation)

    def test_belum_ditetapkan_boleh_tanpa_rujukan_tetapi_tidak_setengah(self):
        fields = dict(perlakuan='belum_ditetapkan', metode='belum_ditetapkan', tarif='', pembilang='', penyebut='')
        self.assertEqual(parsed(**fields, referensi='', pasal='')[11:13], (None, None))
        for kwargs in (dict(referensi=''), dict(pasal='')):
            with self.subTest(kwargs=kwargs), self.assertRaises(pajak.IsianTidakValid):
                parsed(**fields, **kwargs)

    def test_batas_teks_nama_arah_dan_konfirmasi(self):
        self.assertIs(parsed(gantikan_terbuka='1')[-1], True)
        self.assertEqual(parsed(nama='Pajak é & contoh')[1], 'Pajak é & contoh')
        for changes in (dict(kode='abc'), dict(kode='A' * 41), dict(nama=' '), dict(nama='a' * 101),
                        dict(pasal='Ayat\n1'), dict(nama='Halo\x7f'), dict(nama='Halo\x85'),
                        dict(arah='jual/beli'), dict(akun=' akun tak sah'),
                        dict(gantikan_terbuka='0'), dict(gantikan_terbuka=['1', '1']),
                        dict(metode='otomatis'), dict(perlakuan='lain'), dict(kode=['X', 'X'])):
            with self.subTest(changes=changes), self.assertRaises(pajak.IsianTidakValid):
                parsed(**changes)

    def test_gagal_validasi_mempertahankan_teks_form(self):
        values = pajak.form_values(form(tarif='belum', pembilang='03', gantikan_terbuka='1'))
        before = values.copy()
        with self.assertRaises(pajak.IsianTidakValid):
            pajak.parameters(values)
        self.assertEqual(values, before)

    def test_flag_harus_eksplisit(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(pajak.enabled())
            os.environ['LAJUR_PAJAK_ENABLED'] = 'true'
            self.assertFalse(pajak.enabled())
            os.environ['LAJUR_PAJAK_ENABLED'] = '1'
            self.assertTrue(pajak.enabled())


if __name__ == '__main__':
    unittest.main()

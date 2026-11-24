import unittest
from app.jurnal import JurnalTidakValid, nilai_minor, validasi_baris


class JurnalTest(unittest.TestCase):
    def test_seimbang_dan_pecahan(self):
        rows = validasi_baris([{'akun': 'kas', 'debit': '30000.25', 'kredit': '0'},
                               {'akun': 'modal', 'debit': '0', 'kredit': '30000.25'}])
        self.assertEqual((rows[0].debit, rows[1].kredit), (3000025, 3000025))

    def test_nilai_tidak_valid_ditolak(self):
        for value in ('-1', '1.001', 'NaN', '1e2', '', ' 1', '1000000000001'):
            with self.subTest(value=value), self.assertRaises(JurnalTidakValid):
                nilai_minor(value)

    def test_tidak_seimbang_dan_dua_sisi_ditolak(self):
        for rows in ([{'akun': 'kas', 'debit': '10', 'kredit': '0'}, {'akun': 'modal', 'debit': '0', 'kredit': '9'}],
                     [{'akun': 'kas', 'debit': '1', 'kredit': '1'}, {'akun': 'modal', 'debit': '0', 'kredit': '1'}]):
            with self.assertRaises(JurnalTidakValid):
                validasi_baris(rows)

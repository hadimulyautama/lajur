"""Validation before calling the canonical payable writers; SQL behavior is tested on PG."""
from datetime import date
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import biaya_terutang as utang


class KontrakBiayaTerutang(unittest.TestCase):
    def setUp(self):
        self.ident, self.key, self.supplier = (uuid4() for _ in range(3))
        self.conn = Mock()
        self.conn.execute.return_value.fetchone.return_value = (self.ident,)
        self.draf = dict(pemasok_id=str(self.supplier), tanggal='2028-02-29', jatuh_tempo='2028-03-30',
                         akun_beban='5200', jumlah='1250000,00', keterangan=' Sewa gudang ')

    def save(self, **fields):
        return utang.simpan(self.conn, self.ident, 0, self.key, {**self.draf, **fields})

    def test_draft_uses_whole_minor_units_and_date(self):
        self.assertEqual(self.save(), self.ident)
        sql, args = self.conn.execute.call_args.args
        self.assertIn('simpan_biaya_terutang(', sql)
        self.assertEqual(args, (self.ident, 0, self.key, self.supplier, date(2028, 2, 29),
                                date(2028, 3, 30), '5200', 125_000_000, 'Sewa gudang'))

    def test_amount_limits_and_precision_never_round(self):
        for bad in ('0', '-1', '', '.10', '1250.000', '12e3', '1.250.000,00', '1,2.3', '½',
                    '７', '1000000000000.01', None, True):
            with self.subTest(bad=bad), self.assertRaises(utang.IsianTidakValid):
                self.save(jumlah=bad)
        self.conn.execute.assert_not_called()
        for text, minor in (('0,01',1), ('450000',45_000_000), ('1000000000000',100_000_000_000_000)):
            self.save(jumlah=text)
            self.assertEqual(self.conn.execute.call_args.args[1][-2], minor)

    def test_date_supplier_account_description(self):
        for changes in (dict(tanggal='2027-02-29'), dict(jatuh_tempo='2028-02-28'),
                        dict(tanggal='20280229'), dict(pemasok_id='invalid'), dict(akun_beban=''),
                        dict(akun_beban='1100\n'), dict(keterangan=' '), dict(keterangan='a'*421),
                        dict(keterangan='x\x85y')):
            with self.subTest(changes=changes), self.assertRaises(utang.IsianTidakValid):
                self.save(**changes)
        self.conn.execute.assert_not_called()
        self.save(jatuh_tempo='2028-02-29', keterangan='Pemasok été')
        self.assertEqual(self.conn.execute.call_args.args[1][-1], 'Pemasok été')

    def test_revision_id_and_request_key_fail_before_sql(self):
        for revision in (-1, True, 2147483647, '1'):
            with self.subTest(revision=revision), self.assertRaises(utang.IsianTidakValid):
                utang.simpan(self.conn, self.ident, revision, self.key, self.draf)
        for invalid in (None, [], '', '0123456789abcdef'*2, 'xxxx'*9):
            with self.subTest(invalid=invalid), self.assertRaises(utang.IsianTidakValid):
                utang.posting(self.conn, self.ident, 1, invalid)
        with self.assertRaises(utang.IsianTidakValid):
            utang.posting(self.conn, self.ident, 0, self.key)
        self.conn.execute.assert_not_called()

    def test_payment_key_amount_and_reversal_reason_preserved(self):
        self.assertEqual(utang.bayar(self.conn, self.ident, self.key, dict(tanggal='2028-04-02',
                         jumlah='450000', akun_kas='1110')), self.ident)
        self.assertEqual(self.conn.execute.call_args.args[1],
                         (self.ident, self.key, date(2028, 4, 2), '1110', 45_000_000))
        self.conn.reset_mock()
        with self.assertRaises(utang.IsianTidakValid):
            utang.balik(self.conn, self.ident, self.key, dict(tanggal='2028-04-02',alasan=' '))
        self.conn.execute.assert_not_called()
        utang.balik(self.conn, self.ident, self.key, dict(tanggal='2028-04-02',alasan='Tagihan ganda'))
        self.assertEqual(self.conn.execute.call_args.args[1], (self.ident,self.key,date(2028,4,2),'Tagihan ganda'))

    def test_flag_requires_posting_and_contacts(self):
        flags = {'LAJUR_POSTING_ENABLED':'1','LAJUR_KONTAK_ENABLED':'1','LAJUR_BIAYA_TERUTANG_ENABLED':'1'}
        with patch.dict(os.environ, flags, clear=True):
            self.assertTrue(utang.enabled())
            for key in flags:
                with patch.dict(os.environ, {key:'true'}):
                    self.assertFalse(utang.enabled())

    def test_invalid_report_date_and_search_are_read_free(self):
        for bad in ('2026-02-30', '', '2026-W44-1', 0):
            with self.subTest(bad=bad), self.assertRaises(utang.IsianTidakValid):
                utang.laporan(self.conn, bad)
        with self.assertRaises(utang.IsianTidakValid):
            utang.daftar(self.conn, page=0)
        with self.assertRaises(utang.IsianTidakValid):
            utang.pilihan(self.conn, q='a'*101)
        self.conn.execute.assert_not_called()

    def test_form_values_unchanged_after_rejection(self):
        form = {**self.draf,'jumlah':'1,234'}
        before = form.copy()
        with self.assertRaises(utang.IsianTidakValid):
            utang.simpan(self.conn,self.ident,0,self.key,form)
        self.assertEqual(form,before)


if __name__ == '__main__':
    unittest.main()

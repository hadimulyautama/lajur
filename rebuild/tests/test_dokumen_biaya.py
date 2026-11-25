"""Oracle sintetis untuk dokumen biaya multibaris, tanpa database."""
from datetime import date
from fractions import Fraction
from pathlib import Path
import sys
import unittest
from uuid import UUID
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.dokumen_biaya import DokumenTidakValid, PPNPembelian, ReferensiBiaya, pratinjau

from app.dokumen_biaya_form import baca_form, form_workspace, susun_item

ANGKUT, MAKAN, SUPPLIER, PAJAK = (UUID(int=x) for x in range(1, 5))


def item(penerima=ANGKUT, **overrides):
    return dict(dict(penerima=str(penerima), uraian='Ongkos', akun_beban='5600',
                     mode_bayar='langsung', akun_kas='1110', jatuh_tempo='',
                     jumlah='100000', tag=['angkut'], mode_pajak='tanpa_pajak', versi_pajak=''),
                **overrides)


def dokumen(*items, **overrides):
    return dict(dict(nomor='B-001', tanggal='2026-01-15', referensi='UJI-X', items=list(items)), **overrides)


def sumber(recoverable=True):
    return ReferensiBiaya(
        {ANGKUT: None, MAKAN: None, SUPPLIER: '2110'}, frozenset({'5600', '5610'}),
        frozenset({'1110', '1130'}), frozenset({'2110'}), frozenset({'1140'}),
        {PAJAK: PPNPembelian(date(2026, 1, 1), date(2026, 1, 31), Fraction(11, 100),
                             '1140' if recoverable else None, recoverable)},
    )


def journal(result):
    return [(x.akun, x.debit, x.kredit) for x in result.jurnal]


class DokumenBiayaTests(unittest.TestCase):
    def test_dokumen_tunggal_multi_penerima_dan_rekening(self):
        actual = pratinjau(dokumen(item(), item(MAKAN, uraian='Makan operator', akun_kas='1130',
                                                akun_beban='5610', jumlah='75000', tag=['operator'])), sumber())
        self.assertEqual((actual.nomor, actual.tanggal, actual.referensi),
                         ('B-001', date(2026, 1, 15), 'UJI-X'))
        self.assertEqual([r.penerima for r in actual.items], [ANGKUT, MAKAN])
        self.assertEqual([r.tag for r in actual.items], [('angkut',), ('operator',)])
        self.assertEqual(journal(actual), [('5600', 10000000, 0), ('5610', 7500000, 0),
                                           ('1110', 0, 10000000), ('1130', 0, 7500000)])
        self.assertEqual((actual.total, actual.dibayar, actual.terutang), (17500000, 17500000, 0))

    def test_termasuk_dan_di_luar_pajak_menghasilkan_total_sama(self):
        for mode, jumlah in [('termasuk', '111000'), ('belum_termasuk', '100000')]:
            with self.subTest(mode=mode):
                preview = pratinjau(dokumen(item(mode_pajak=mode, jumlah=jumlah,
                                                  versi_pajak=str(PAJAK))), sumber())
                row, = preview.items
                self.assertEqual((row.nilai_sebelum_pajak, row.ppn, row.total), (10000000, 1100000, 11100000))
                self.assertEqual(journal(preview), [('1140', 1100000, 0), ('5600', 10000000, 0),
                                                    ('1110', 0, 11100000)])

    def test_baris_terutang_tidak_mengurangi_kas_sebelum_dibayar(self):
        pending = item(SUPPLIER, mode_bayar='terutang', akun_kas='', jatuh_tempo='2026-01-21',
                       mode_pajak='belum_termasuk', versi_pajak=str(PAJAK))
        preview = pratinjau(dokumen(item(), pending), sumber(recoverable=False))
        self.assertEqual(journal(preview), [('5600', 21100000, 0), ('1110', 0, 10000000),
                                            ('2110', 0, 11100000)])
        self.assertEqual((preview.dibayar, preview.terutang), (10000000, 11100000))
        self.assertEqual(preview.items[1].penerima, SUPPLIER)
        self.assertEqual(preview.items[1].jatuh_tempo, date(2026, 1, 21))


    def test_dua_penerima_berbeda_pada_akun_utang_sama_tetap_terpisah(self):
        supplier2 = UUID(int=5)
        ref = sumber(recoverable=False)
        ref = ReferensiBiaya(dict(ref.penerima) | {supplier2: '2110'}, ref.akun_beban,
                             ref.akun_kas, ref.akun_utang, ref.akun_pajak, ref.pajak)
        def payable(who, due, tag):
            return item(who, mode_bayar='terutang', akun_kas='', jatuh_tempo=due,
                        mode_pajak='belum_termasuk', versi_pajak=str(PAJAK), tag=[tag])
        result = pratinjau(dokumen(
            item(), item(MAKAN, akun_kas='1130', jumlah='75000'),
            payable(SUPPLIER,'2026-01-22','satu'), payable(supplier2,'2026-01-26','dua')),ref)
        self.assertEqual((result.total,result.dibayar,result.terutang),(39700000,17500000,22200000))
        self.assertIn(('2110',0,22200000),journal(result))
        self.assertEqual([(x.penerima,x.total,x.tag) for x in result.items[2:]],
                         [(SUPPLIER,11100000,('satu',)),(supplier2,11100000,('dua',))])

    def test_pengelompokan_jurnal_tidak_menyatukan_identitas_item(self):
        result = pratinjau(dokumen(item(), item(MAKAN, tag=['shift malam'])), sumber())
        self.assertEqual(len(result.items), 2)
        self.assertEqual(journal(result), [('5600', 20000000, 0), ('1110', 0, 20000000)])
        self.assertEqual(result.items[1].tag, ('shift malam',))

    def test_tolak_akun_penerima_versi_asing_tanggal_dan_field_invalid(self):
        variants = (
            dokumen(item(UUID(int=99))),
            dokumen(item(akun_kas='9900')),
            dokumen(item(pembilang='1')),
            dokumen(item(mode_pajak='tanpa_pajak', versi_pajak=str(PAJAK))),
            dokumen(item(mode_pajak='termasuk', versi_pajak=str(UUID(int=99)))),
            dokumen(item(mode_pajak='termasuk', versi_pajak=str(PAJAK)), tanggal='2026-02-01'),
            dokumen(item(SUPPLIER, mode_bayar='terutang', jatuh_tempo='2026-01-20')),
            dokumen(item(SUPPLIER, mode_bayar='terutang', akun_kas='', jatuh_tempo='2026-01-01')),
            dokumen(item(), tanggal='2026-02-31'), dokumen(item(), nomor=' '),
        )
        for raw in variants:
            with self.subTest(raw=raw), self.assertRaises(DokumenTidakValid):
                pratinjau(raw, sumber())

    def test_pembulatan_satu_sen_dan_limit_total(self):
        taxed = item(mode_pajak='belum_termasuk', versi_pajak=str(PAJAK), jumlah='0.05')
        result = pratinjau(dokumen(taxed), sumber())
        self.assertEqual((result.total, result.items[0].ppn), (6, 1))
        with self.assertRaisesRegex(DokumenTidakValid, 'batas nilai'):
            pratinjau(dokumen(item(jumlah='1000000000000'), item(jumlah='1')), sumber())

    def test_same_tax_version_can_be_input_tax_or_expense_on_different_items(self):
        first = item(mode_pajak='belum_termasuk', versi_pajak=str(PAJAK), kredit_ppn='masukan')
        second = item(SUPPLIER, mode_bayar='terutang', akun_kas='', jatuh_tempo='2026-01-21',
                      mode_pajak='termasuk', jumlah='111000', versi_pajak=str(PAJAK), kredit_ppn='beban')
        result = pratinjau(dokumen(first, second), sumber())
        self.assertEqual((result.total, result.dibayar, result.terutang), (22200000,11100000,11100000))
        self.assertEqual(journal(result), [('1140',1100000,0),('5600',21100000,0),
                                          ('1110',0,11100000),('2110',0,11100000)])

    def test_taxed_review_requires_proof_and_positive_net_like_posting(self):
        taxed = item(mode_pajak='belum_termasuk', versi_pajak=str(PAJAK), kredit_ppn='masukan')
        with self.assertRaisesRegex(DokumenTidakValid, 'referensi bukti'):
            pratinjau(dokumen(taxed, referensi=''), sumber())
        ref = sumber()
        ref = ReferensiBiaya(ref.penerima, ref.akun_beban, ref.akun_kas, ref.akun_utang, ref.akun_pajak,
            {PAJAK: PPNPembelian(date(2026,1,1),None,Fraction(1),'1140',True)})
        with self.assertRaisesRegex(DokumenTidakValid, 'minimal satu sen'):
            pratinjau(dokumen(item(mode_pajak='termasuk',jumlah='0.01',versi_pajak=str(PAJAK))),ref)

    def test_existing_duplicate_tags_remain_readable_like_the_canonical_writer(self):
        result = pratinjau(dokumen(item(tag=['A','a'])), sumber())
        self.assertEqual(result.items[0].tag, ('A','a'))

    def test_browser_fields_keep_per_item_values_and_escape(self):
        rows = [item(uraian='Angkut <contoh>'), item(MAKAN, akun_kas='1130', tag=['shift malam', 'makan'])]
        values = dokumen(*rows)
        markup = form_workspace(values, {'penerima': [(ANGKUT, 'A & B'), (MAKAN, 'Makan')],
                                         'akun_kas': [('1110', 'Bank'), ('1130', 'Kas kecil')]})
        self.assertIn('Angkut &lt;contoh&gt;', markup)
        self.assertIn('A &amp; B', markup)
        for index in (1, 2):
            for key in ('penerima', 'akun_kas', 'akun_beban', 'tag', 'mode_pajak'):
                self.assertIn(f'name="item[{index}][{key}]"', markup)
        self.assertIn('value="1130" selected', markup)
        self.assertIn('shift malam, makan', markup)


    def test_reorder_draft_inputs_never_duplicate_money(self):
        first = item(tag=['truk'])
        second = item(MAKAN, akun_kas='1130')
        source = dokumen(first, second)
        changed, focus = susun_item(source, 'salin:1')
        self.assertEqual(focus, 2)
        self.assertEqual(changed['items'][2], second)
        self.assertEqual(changed['items'][1]['penerima'], first['penerima'])
        self.assertNotIn('jumlah', changed['items'][1])
        self.assertNotIn('uraian', changed['items'][1])
        self.assertEqual(len(source['items']), 2)
        self.assertIn('autofocus', form_workspace(changed, {}, focus=focus))
        removed, focus = susun_item(changed, 'hapus:2')
        self.assertEqual(removed, source)
        self.assertEqual(focus, 2)
        added, focus = susun_item(removed, 'tambah')
        self.assertEqual((added['items'][-1], focus), ({}, 3))
        with self.assertRaises(DokumenTidakValid):
            susun_item(dokumen(first), 'hapus:1')
        with self.assertRaises(DokumenTidakValid):
            susun_item(dokumen(*([first] * 40)), 'tambah')

    def test_form_decoder_keeps_rows_separate_and_rejects_duplicates(self):
        pairs = [('nomor','X1'), ('tanggal','2026-01-15'), ('referensi','R'),
                 ('csrf','X'),('company','C'),('request_key','K'),('revisi','0')]
        rows = [item(), item(MAKAN, akun_kas='1130', tag=['shift malam','makan'])]
        for index, row in enumerate(rows, 1):
            pairs.extend((f'item[{index}][{key}]', ', '.join(value) if key=='tag' else value)
                         for key, value in row.items())
        raw = urlencode(pairs).encode('ascii')
        decoded, context = baca_form(raw)
        self.assertEqual(decoded['items'], rows)
        self.assertEqual(context['company'], 'C')
        self.assertEqual(baca_form(raw + b'&aksi=salin%3A2')[1]['aksi'], 'salin:2')
        with self.assertRaisesRegex(DokumenTidakValid, 'Tindakan'):
            baca_form(raw + b'&aksi=posting')
        with self.assertRaisesRegex(DokumenTidakValid, 'dua kali'):
            baca_form(raw + b'&nomor=Y')
        with self.assertRaisesRegex(DokumenTidakValid, 'urutan'):
            baca_form(raw.replace(b'item%5B2%5D', b'item%5B3%5D'))


if __name__ == '__main__':
    unittest.main()

"""Presentation and release flag tests without business data."""
from datetime import date
from pathlib import Path
import os
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app import biaya_nav, kas_bank, kas_bank_web
from app.main import app


class KasBankTests(unittest.TestCase):
    def test_angka_rupiah_positif_negatif_dan_nol(self):
        self.assertEqual(kas_bank.rupiah(0), 'Rp0,00')
        self.assertEqual(kas_bank.rupiah(12500001), 'Rp125.000,01')
        self.assertEqual(kas_bank.rupiah(-25), '−Rp0,25')

    def test_laporan_kosong_dan_keterangan_diamankan(self):
        empty = kas_bank_web._ringkasan([], [])
        self.assertIn('Belum ada mutasi', empty)
        self.assertIn('Saldo buku', empty)
        self.assertNotIn('Catat biaya tunai', empty)
        self.assertNotIn('href="/biaya/baru"', empty)
        posted = kas_bank_web._ringkasan([('1110','Kas & Kantor',False,-25)],
                   [(uuid4(),date(2026,1,1),'<uji>','1110',0,25,1)])
        for text in ('&lt;uji&gt;', 'Kas &amp; Kantor (nonaktif)', '−Rp0,25'):
            self.assertIn(text,posted)

    def test_form_menunggu_rekening_dan_mempertahankan_masukan(self):
        ctx=(uuid4(),uuid4(),'hash')
        self.assertIn('button disabled', kas_bank_web._form(ctx,'csrf',uuid4(),[]))
        result=kas_bank_web._form(ctx,'csrf',uuid4(),
                [('1110','Kas','aset'),('5600','Administrasi','beban')],
                dict(sumber='1110',beban='5600',jumlah='2.999',keterangan='"ongkos"'),'Periksa jumlah.')
        for text in ('value="1110" selected','value="5600" selected','value="2.999"',
                     'value="&quot;ongkos&quot;"','role="alert"'):
            self.assertIn(text,result)
        self.assertNotIn('button disabled',result)
        self.assertIn('method="post" action="/biaya/baru"', result)

    def test_rekonsiliasi_unknown_is_not_inferred_from_posting(self):
        html = kas_bank_web._ringkasan([('1110','Kas sintetis',True,125)],
               [(uuid4(),date(2026,12,7),'Posted contoh','1110',125,0,1)])
        self.assertIn('data-record-label="Rekonsiliasi">Belum diverifikasi', html)
        self.assertIn('Status posting tidak membuktikan rekonsiliasi', html)
        self.assertNotIn('>Reconciled<', html)
        self.assertNotIn('>Unreconciled<', html)
        self.assertNotIn('method="post"', html)

    def test_account_links_use_existing_guarded_record_destinations(self):
        with patch.dict(os.environ, {'LAJUR_BUKU_BESAR_ENABLED':'1'}):
            html = kas_bank_web._ringkasan([('1110','<Kas>',False,125)], [])
        self.assertIn('/buku-besar?akun=1110&amp;mode=expanded&amp;kosong=1', html)
        self.assertIn('&lt;Kas&gt; (nonaktif)</a>', html)
        self.assertIn('/akun/1110/ubah', html)
        with patch.dict(os.environ, {'LAJUR_BUKU_BESAR_ENABLED':'0'}):
            html = kas_bank_web._ringkasan([('1110','Kas',True,0)], [])
        self.assertNotIn('href="/buku-besar?', html)
        self.assertIn('/akun/1110/ubah', html)

    def test_loading_pagers_exist_before_balance_queries_complete(self):
        html = kas_bank_web._ringkasan()
        self.assertIn('data-list-key="saldo_page"', html)
        self.assertIn('data-list-key="page"', html)
        self.assertEqual(html.count('name="per_page"'), 2)
        self.assertNotIn('class="page-link"', html)
        for amount in ('10','20','50','100'):
            self.assertIn('value="'+amount+'"', html)

    def test_cara_bayar_links_never_submit_and_disabled_flag_hides_later(self):
        now = biaya_nav.choice('sekarang', True)
        later = biaya_nav.choice('nanti', True)
        self.assertIn('<span aria-current="page">Tambah biaya dibayar</span>', now)
        self.assertIn('<span aria-current="page">Tambah biaya terutang</span>', later)
        for screen in (now, later):
            self.assertNotIn('href="/biaya"', screen)
            self.assertIn('Halaman biaya format sebelumnya', screen)
            self.assertNotIn('<form', screen)
        self.assertNotIn('Bayar nanti', biaya_nav.choice('sekarang', False))

    def test_biaya_requires_login_and_keeps_posting_flag(self):
        with patch.dict(os.environ,{'LAJUR_POSTING_ENABLED':'1'}), TestClient(app) as client:
            with patch('app.web._settings', return_value=('testserver', 'unused')):
                self.assertEqual(client.get('/biaya').status_code,401)
                self.assertEqual(client.get('/biaya/baru').status_code,401)

    def test_flag_menutup_seluruh_rute(self):
        with patch.dict(os.environ,{'LAJUR_POSTING_ENABLED':'0'}), TestClient(app) as client:
            self.assertEqual(client.get('/kas-bank').status_code,404)
            with patch('app.web._settings', return_value=('testserver', 'unused')):
                self.assertEqual(client.get('/biaya').status_code,404)
                self.assertEqual(client.get('/biaya/baru').status_code,404)
            self.assertEqual(client.get('/kas-bank/biaya').status_code,404)
            self.assertEqual(client.post('/kas-bank/biaya',data={}).status_code,404)


if __name__=='__main__':
    unittest.main()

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
from app import kas_bank, kas_bank_web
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
        posted = kas_bank_web._ringkasan([('1110','Kas & Kantor',False,-25)],
                   [(uuid4(),date(2026,1,1),'<uji>','1110',0,25)])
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

    def test_flag_menutup_seluruh_rute(self):
        with patch.dict(os.environ,{'LAJUR_POSTING_ENABLED':'0'}), TestClient(app) as client:
            self.assertEqual(client.get('/kas-bank').status_code,404)
            self.assertEqual(client.get('/kas-bank/biaya').status_code,404)
            self.assertEqual(client.post('/kas-bank/biaya',data={}).status_code,404)


if __name__=='__main__':
    unittest.main()

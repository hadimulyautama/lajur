"""UI boundaries complement the independent PostgreSQL payment-history oracle."""
from datetime import date
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import uuid4
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.dokumen_biaya import DokumenTidakValid
from app.dokumen_biaya_koreksi_web import _locked,_cash_preview
from app.dokumen_biaya_form import form_workspace
from test_dokumen_biaya import item
from test_pajak_stream import Markup


class PartialFormTests(unittest.TestCase):
    def setUp(self):
        self.person=uuid4()
        self.fixed=dict(penerima=self.person,nama='Penerima asal',rekening='2100',minimum=3000000,dibayar=3000000,bruto=11100000)
        self.meta=dict(nomor_akar='BY-TEST',tanggal=date(2026,7,12),revisi=1,item_kas={},item_bayar={1:self.fixed},jumlah_item=2)
        self.values=dict(nomor='BY-TEST',tanggal='2026-07-12',referensi='',items=[item(self.person,jumlah='50000',mode_bayar='terutang',akun_kas=''),item(self.person,jumlah='111000',mode_bayar='terutang',akun_kas='')])

    def test_paid_recipient_and_history_floor_are_visible_without_javascript(self):
        html=form_workspace(self.values,{},payable_only=True,paid_locks={1:self.fixed},retained_count=2)
        inputs=Markup(html).find('input',name='item[1][penerima]')
        self.assertEqual(len(inputs),1);self.assertEqual(inputs[0]['value'],str(self.person))
        self.assertIn('Bruto minimum untuk seluruh histori: Rp30.000,00',html)
        self.assertNotIn('value="hapus:1"',html);self.assertNotIn('value="salin:2"',html)
        self.assertNotIn('value="langsung"',html)

    def test_gross_floor_not_document_total_controls_each_paid_item(self):
        with self.assertRaises(DokumenTidakValid):
            _cash_preview(SimpleNamespace(items=[SimpleNamespace(total=2000000,akun_lawan='2100'),SimpleNamespace(total=11100000,akun_lawan='2100')]),self.meta)
        _cash_preview(SimpleNamespace(items=[SimpleNamespace(total=5000000,akun_lawan='2100'),SimpleNamespace(total=11100000,akun_lawan='2100')]),self.meta)

    def test_changed_contact_ap_mapping_cannot_repay_through_a_new_account(self):
        with self.assertRaises(DokumenTidakValid):
            _cash_preview(SimpleNamespace(items=[SimpleNamespace(total=5000000,akun_lawan='2199')]),self.meta)

    def test_paid_identity_and_original_positions_are_preserved(self):
        _locked(self.values,self.meta,1)
        self.values['items'][0]['penerima']=str(uuid4())
        with self.assertRaises(DokumenTidakValid):_locked(self.values,self.meta,1)
        self.values['items'][0]['penerima']=str(self.person);self.values['items'].pop()
        with self.assertRaises(DokumenTidakValid):_locked(self.values,self.meta,1)

if __name__=='__main__':unittest.main()

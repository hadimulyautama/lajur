"""Boundary tests for locked cash inputs; PostgreSQL validates posted values independently."""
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


class MixedFormTests(unittest.TestCase):
    def setUp(self):
        self.person=uuid4()
        self.cash=dict(penerima=self.person,nama='Penerima kas contoh',rekening='1110',bruto=11100000)
        self.meta=dict(nomor_akar='BY-TEST',tanggal=date(2026,7,12),revisi=1,item_kas={1:self.cash},jumlah_item=2)
        self.values=dict(nomor='BY-TEST',tanggal='2026-07-12',referensi='BUKTI',items=[item(self.person,jumlah='111000'),item(self.person,jumlah='200000',mode_bayar='terutang',akun_kas='')])

    def test_cash_mode_account_and_recipient_are_submitted_once_and_not_as_ap(self):
        html=form_workspace(self.values,{},payable_only=True,cash_locks={1:self.cash},retained_count=2)
        mark=Markup(html)
        for field,expected in [('penerima',str(self.person)),('mode_bayar','langsung'),('akun_kas','1110')]:
            found=mark.find('input',name='item[1]['+field+']')
            self.assertEqual(len(found),1);self.assertEqual(found[0]['value'],expected)
        self.assertNotIn('value="hapus:1"',html);self.assertNotIn('value="salin:2"',html)
        self.assertIn('Rp111.000,00',html)
        self.values['items'].append(item(self.person,mode_bayar='terutang',akun_kas=''))
        html=form_workspace(self.values,{},payable_only=True,cash_locks={1:self.cash},retained_count=2)
        self.assertIn('value="hapus:3"',html)

    def test_raw_price_is_not_used_as_the_cash_gross_guard(self):
        _locked(self.values,self.meta,1)
        #100k exclPPN and111k inclPPN can both produce111k gross; check the calculated total.
        self.values['items'][0]['jumlah']='100000'
        _locked(self.values,self.meta,1)
        _cash_preview(SimpleNamespace(items=[SimpleNamespace(total=11100000),SimpleNamespace(total=20000000)]),self.meta)
        with self.assertRaises(DokumenTidakValid):
            _cash_preview(SimpleNamespace(items=[SimpleNamespace(total=11000000),SimpleNamespace(total=20000000)]),self.meta)

    def test_tampering_or_removing_source_cash_is_rejected(self):
        self.values['items'][0]['penerima']=str(uuid4())
        with self.assertRaises(DokumenTidakValid):_locked(self.values,self.meta,1)
        self.values['items'][0]['penerima']=str(self.person)
        self.values['items'].pop()
        with self.assertRaises(DokumenTidakValid):_locked(self.values,self.meta,1)

    def test_all_ap_contract_still_rejects_new_cash(self):
        with self.assertRaises(DokumenTidakValid):_locked(self.values,dict(self.meta,item_kas={}),1)

if __name__=='__main__':unittest.main()

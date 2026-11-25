"""All-cash UX boundaries and independent debit-minus-credit impact examples."""
from datetime import date
from pathlib import Path
import sys
from types import SimpleNamespace as S
from unittest.mock import patch
from uuid import uuid4
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.dokumen_biaya import DokumenTidakValid
from app.dokumen_biaya_form import form_workspace
from app import dokumen_biaya_koreksi_web as screen,kas_bank
from test_dokumen_biaya import item
from test_pajak_stream import Markup


class DirectCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.person=uuid4();self.other=uuid4()
        self.meta=dict(nomor_akar='BY-TEST',tanggal=date(2026,7,12),revisi=1,semua_langsung=True,item_kas={},item_bayar={},jumlah_item=0)
        self.values=dict(nomor='BY-TEST',tanggal='2026-07-12',referensi='',items=[item(self.person,jumlah='50000',akun_kas='1131')])

    def test_cash_recipient_bank_and_amount_editable_without_mode_conversion(self):
        html=form_workspace(self.values,dict(akun_kas=[('1131','Bank A'),('1132','Bank B')]),immediate_only=True)
        mark=Markup(html)
        for field in ('penerima','akun_kas'):
            self.assertEqual(len(mark.find('select',name='item[1]['+field+']')),1)
            self.assertEqual(len(mark.find('input',name='item[1]['+field+']')),0)
        self.assertEqual(mark.find('input',name='item[1][mode_bayar]')[0]['value'],'langsung')
        self.assertEqual(mark.find('input',name='item[1][jatuh_tempo]')[0]['value'],'')
        self.assertFalse(mark.find('select',name='item[1][mode_bayar]'))
        self.assertNotIn('pembayaran asal tetap',html)
        self.values['items'][0].update(penerima=str(self.other),akun_kas='1132',jumlah='88800')
        screen._locked(self.values,self.meta,1)
        self.values['items'][0]['mode_bayar']='terutang'
        with self.assertRaisesRegex(DokumenTidakValid,'tetap langsung'):screen._locked(self.values,self.meta,1)

    def test_add_remove_and_reorder_have_no_paid_ordinal_lock(self):
        self.values['items'] += [item(self.other,akun_kas='1132')]
        screen._locked(self.values,self.meta,1)
        html=form_workspace(self.values,{},immediate_only=True)
        self.assertIn('value="hapus:1"',html);self.assertIn('value="salin:1"',html)
        self.values['items'].reverse();screen._locked(self.values,self.meta,1)
        self.values['items'].pop();screen._locked(self.values,self.meta,1)
        self.values['tanggal']='2026-07-13'
        with self.assertRaises(DokumenTidakValid):screen._locked(self.values,self.meta,1)

    def comparison(self,old_gl,new_gl,old_people,new_items,old_items):
        def execute(query,args=None):
            if 'SELECT b.akun' in query:rows=old_gl
            elif 'SELECT kode FROM kas' in query:rows=[('1131',),('1132',),('1110',)]
            elif 'SELECT penerima_id' in query:rows=old_people
            else:raise AssertionError('Unexpected query')
            return S(fetchall=lambda:rows)
        conn=S(execute=execute);result=S(items=new_items,jurnal=[S(akun=a,debit=d,kredit=c) for a,d,c in new_gl],total=sum(x.total for x in new_items),terutang=0,dibayar=sum(x.total for x in new_items))
        labels={str(self.person):'A',str(self.other):'C','1131':'Bank A','1132':'Bank B','1110':'Kas'}
        with patch.object(screen.base,'_detail_items',return_value=old_items),patch.object(screen.partial,'installed',return_value=False),patch.object(screen.preview,'ringkasan',return_value=''):
            return screen._comparison(conn,uuid4(),result,labels,immediate=True)

    def test_bank_delta_and_changed_recipient_visible_even_when_same_document_total(self):
        old=[(None,None,None,None,10000000,1100000,11100000,'langsung',0,None,None,{'pencatatan':'masukan'}),(None,None,None,None,7500000,0,7500000,'langsung',0,None,None,None)]
        rows=[S(penerima=self.other,akun_lawan='1132',total=8880000,nilai_sebelum_pajak=8000000,ppn=880000,snapshot_ppn=S(dapat_dikreditkan=True),mode_bayar='langsung'),S(penerima=self.person,akun_lawan='1131',total=7220000,nilai_sebelum_pajak=7000000,ppn=220000,snapshot_ppn=S(dapat_dikreditkan=False),mode_bayar='langsung')]
        html=self.comparison([('1131',0,11100000),('1132',0,7500000)],[('1131',0,7220000),('1132',0,8880000)],[(self.person,'A','1131',11100000),(self.person,'A','1132',7500000)],rows,old)
        self.assertIn('+'+kas_bank.rupiah(3880000),html);self.assertIn(kas_bank.rupiah(-1380000),html)
        self.assertIn('Pembayaran buku per penerima dan rekening',html);self.assertIn('C · 1132',html)
        self.assertIn('Debit asal',html);self.assertIn('Kredit pengganti',html)

    def test_cash_account_with_tax_debit_uses_whole_gl_not_item_gross(self):
        old=[(None,None,None,None,10000000,1100000,11100000,'langsung',0,None,None,{'pencatatan':'masukan'})]
        rows=[S(penerima=self.other,akun_lawan='1110',total=8880000,nilai_sebelum_pajak=8000000,ppn=880000,snapshot_ppn=S(dapat_dikreditkan=True),mode_bayar='langsung')]
        html=self.comparison([('1110',1100000,11100000)],[('1110',880000,8880000)],[(self.person,'A','1110',11100000)],rows,old)
        bank_section=html.split('aria-label="Dampak saldo kas dan bank"',1)[1].split('</section>',1)[0]
        self.assertIn('+'+kas_bank.rupiah(2000000),bank_section)
        self.assertNotIn('+'+kas_bank.rupiah(2220000),bank_section)

if __name__=='__main__':unittest.main()

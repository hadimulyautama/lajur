"""Copy accounting input only; preserve tax instructions even while writes pause."""
from datetime import date
from contextlib import nullcontext
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import faktur_jasa_duplikat as copy_invoice, faktur_jasa_web as ui


class Inputs(HTMLParser):
    def __init__(self,html):
        super().__init__();self.fields={};self.feed(html)
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if tag=='input' and d.get('name'):self.fields[d['name']]=d.get('value','')


class CopyContract(unittest.TestCase):
    def source(self):
        return (uuid4(),'FJ-OLD',uuid4(),'Contoh',date(2026,7,1),date(2026,7,31),'Bukti lama',
                [dict(produk=str(uuid4()),rev='1',qty='2',harga='500000',mode_ppn='belum_termasuk',
                      versi_ppn=str(uuid4()),jurnal='do-not-copy',nilai=111000000)],
                [{'neto':100000000,'ppn':11000000}],1,uuid4(),111000000,61000000)

    def test_unsaved_copy_keeps_only_editable_input(self):
        row=self.source();today=date(2026,11,26)
        values=copy_invoice.values(row,today)
        self.assertEqual(set(values),{'pelanggan','tanggal','jatuh_tempo','ref','items'})
        self.assertEqual(values['tanggal'],today.isoformat())
        self.assertEqual(values['jatuh_tempo'],today.isoformat())
        self.assertEqual(values['ref'],'')
        self.assertEqual(set(values['items'][0]),copy_invoice.FIELDS)
        self.assertEqual(values['items'][0]['harga'],'500000')
        values['items'][0]['harga']='300000'
        self.assertEqual(row[7][0]['harga'],'500000')

    def test_paused_tax_survives_form_roundtrip_and_blocks_save(self):
        row=self.source();values=copy_invoice.values(row,date(2026,11,26))
        active=('actor',uuid4(),'csrf');request=SimpleNamespace(cookies={'lajur_csrf':'synthetic'})
        with patch.object(ui,'ppn_enabled',return_value=False),patch.object(ui.web,'_company_hidden',return_value=''):
            html=ui.editor(request,active,uuid4(),0,uuid4(),values,([],[],[]),source=row[0],source_number=row[1])
        fields=Inputs(html).fields
        fields.update(q='',pelanggan=values['pelanggan'],aksi='lihat',**{'item[1][jasa]':values['items'][0]['produk']+'|1'})
        self.assertEqual(ui.parse_editor(fields)['items'],values['items'])
        self.assertIn('value="simpan" disabled',html)
        self.assertIn('PPN Jual sedang dijeda',html)
        self.assertIn('/penjualan/'+str(row[0])+'">Batal</a>',html)
        self.assertIn('belum disimpan',html)

    def test_paused_non_tax_copy_can_be_saved_normally(self):
        row=list(self.source());row[7]=[dict(produk=str(uuid4()),rev='1',qty='1',harga='100')]
        values=copy_invoice.values(row,date(2026,11,26))
        with patch.object(ui,'ppn_enabled',return_value=False),patch.object(ui.web,'_company_hidden',return_value=''):
            html=ui.editor(SimpleNamespace(cookies={}),('actor',uuid4(),'csrf'),uuid4(),0,uuid4(),values,([],[],[]),source=row[0])
        self.assertIn('value="simpan">',html)
        self.assertNotIn('value="simpan" disabled',html)

    def test_tax_pause_after_loading_retains_copy_inputs_without_write(self):
        row=self.source();values=copy_invoice.values(row,date(2026,11,26));item=values['items'][0]
        form=dict(csrf='synthetic',company=str(uuid4()),key=str(uuid4()),rev='0',aksi='simpan',q='',
                  pelanggan=values['pelanggan'],tanggal=values['tanggal'],jatuh_tempo=values['jatuh_tempo'],
                  ref='Referensi baru',salinan_dari=str(row[0]))
        form.update({'item[1][jasa]':item['produk']+'|1','item[1][qty]':'3','item[1][harga]':'123456',
                     'item[1][mode_ppn]':item['mode_ppn'],'item[1][versi_ppn]':item['versi_ppn']})
        conn=Mock();request=SimpleNamespace(cookies={});active=('actor',uuid4(),'csrf')
        from fastapi.responses import HTMLResponse
        with patch.object(ui,'_auth',return_value=(active,0,uuid4())), \
             patch.object(ui.web,'_principal',side_effect=lambda *a,**k:nullcontext(conn)), \
             patch.object(ui.faktur_jasa,'execute',return_value=Mock(fetchone=lambda:row)), \
             patch.object(ui.faktur_koreksi.gate,'installed',return_value=False), \
             patch.object(ui.faktur_hapus,'receipt',return_value=None), \
             patch.object(ui,'choices',return_value=([],[],[])),patch.object(ui,'ppn_enabled',return_value=False), \
             patch.object(ui.web,'_company_hidden',return_value=''), \
             patch.object(ui.web,'_page',side_effect=lambda title,body,active:HTMLResponse(body)):
            response=ui._write(request,uuid4(),form)
        self.assertEqual(response.status_code,409)
        html=response.body.decode();fields=Inputs(html).fields
        self.assertEqual(fields['item[1][harga]'],'123456')
        self.assertEqual(fields['item[1][qty]'],'3')
        self.assertEqual(fields['item[1][versi_ppn]'],item['versi_ppn'])
        self.assertEqual(fields['salinan_dari'],str(row[0]))
        self.assertIn('Referensi baru',html)
        self.assertIn('Isian dan pengaturan PPN Anda tetap ada',html)
        conn.execute.assert_not_called()


if __name__=='__main__':unittest.main()

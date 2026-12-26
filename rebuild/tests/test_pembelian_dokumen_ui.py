import unittest
from html.parser import HTMLParser
from uuid import uuid4
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_dokumen_ui as ui,pembelian_dokumen_form as f


class Nodes(HTMLParser):
    def __init__(self,body):
        super().__init__();self.tags=[];self.level=0;self.bad_close=False;self.feed(body)
    def handle_starttag(self,tag,attrs):
        self.tags.append((tag,dict(attrs)))
        if tag=='fieldset':self.level+=1
    def handle_endtag(self,tag):
        if tag=='fieldset':
            self.level-=1
            if self.level<0:self.bad_close=True


class NewSupplierEditor(unittest.TestCase):
    def test_no_asset_account_or_depreciation_controls(self):
        v=f.initial(uuid4(),'csrf');body=ui.editor(uuid4(),v,dict(items=[],more=False),None);parsed=Nodes(body)
        names={a.get('name')for t,a in parsed.tags if t in('input','select','textarea')}
        self.assertIn('pemasok',names);self.assertIn('item.0.nama',names);self.assertIn('item.0.jumlah',names)
        self.assertNotIn('aset',names);self.assertNotIn('mode',names);self.assertNotIn('akun_aset',names)
        self.assertNotIn('/aset-tetap/baru',body);self.assertEqual(parsed.level,0);self.assertFalse(parsed.bad_close)
        self.assertIn('Pilihan pemasok berikutnya',body)

    def test_cancel_returns_to_the_list_or_document_it_was_opened_from(self):
        doc=uuid4();empty=dict(items=[],more=False)
        for kind,tab in(('penawaran','penawaran'),('pesanan','pemesanan'),('pembelian','tagihan')):
            v=f.initial(uuid4(),'csrf',kind);self.assertIn('<a data-nav-cancel class="action secondary" href="/pembelian-aset?tab='+tab+'">',ui.editor(doc,v,empty,None))
            record=dict(revisi=1,snapshot=dict(pemasok=dict(nama='Contoh'),isian=v['raw']))
            self.assertIn('href="/pembelian-aset/dokumen/'+str(doc)+'?tab='+tab+'">Batal',ui.editor(doc,f.initial(uuid4(),'csrf',kind,record=record),empty,record))

    def test_full_conversion_limit_is_visible_and_source_quantities_locked(self):
        v=f.initial(uuid4(),'csrf');v['raw']['item'][0].update(nama='Mesin baru',jumlah='5',harga='1000000')
        record=dict(revisi=1,snapshot=dict(pemasok=dict(nama='Pemasok contoh'),isian=v['raw'],asal_penawaran=dict(versi=str(uuid4()))))
        v=f.initial(uuid4(),'csrf','pesanan',record=record)
        body=ui.editor(uuid4(),v,dict(items=[],more=False),record);parsed=Nodes(body)
        self.assertIn('Pemesanan dan penerimaan sebagian belum tersedia',body)
        for field in('jumlah','satuan'):
            control=next(a for t,a in parsed.tags if a.get('name')=='item.0.'+field)
            self.assertIn('readonly',control)
        self.assertEqual(next(a['value']for t,a in parsed.tags if a.get('name')=='item.0.jumlah'),'5')
        self.assertTrue(all('disabled'in a for t,a in parsed.tags if t=='button'and(a.get('value','').startswith('hapus_baris.')or a.get('value')=='tambah_baris')))

    def test_error_rerender_uses_current_server_record_after_parse(self):
        from starlette.datastructures import FormData
        v=f.initial(uuid4(),'csrf','pesanan');v['raw']['item'][0].update(nama='Mesin',jumlah='5',harga='1000000')
        pairs=list((k,v[k])for k in f.CONTROL)+[(k,v['raw'][k])for k in f.HEADER]+[(f'item.{i}.{k}',x)for i,row in enumerate(v['raw']['item'])for k,x in row.items()]
        parsed=f.parse(FormData(pairs));record=dict(snapshot=dict(pemasok=dict(nama='Pemasok contoh'),asal_penawaran=dict(versi=str(uuid4()))))
        body=ui.editor(uuid4(),parsed,dict(items=[],more=False),record,error='Periksa tanggal')
        controls=Nodes(body).tags
        for name in('item.0.jumlah','item.0.satuan'):
            self.assertIn('readonly',next(a for t,a in controls if a.get('name')==name))
        self.assertNotIn('source_quantities_locked',parsed)

    def test_totals_render_without_javascript_and_error_opens_correct_group(self):
        v=f.initial(uuid4(),'csrf');v['raw']['item'][0].update(nama='Mesin',jumlah='2',harga='50000000')
        body=ui.editor(uuid4(),v,dict(items=[],more=False),None,error='Periksa spesifikasi',field='item.0.spesifikasi')
        nodes=Nodes(body).tags
        self.assertTrue(any(t=='details'and'open'in a for t,a in nodes))
        self.assertIn('Rp100.000.000',body)
        self.assertIn('aria-invalid="true"',body)
        self.assertNotIn('maxlength="2000" aria-invalid',body)

    def test_short_form_folds_optional_fields_and_keeps_their_values(self):
        import re
        for kind in('penawaran','pesanan','pembelian'):
            v=f.initial(uuid4(),'csrf',kind);body=re.sub('<(template|script).*?</\\1>','',ui.editor(uuid4(),v,dict(items=[],more=False),None),flags=re.S)
            folded=re.search('<details data-optional-details>(.*?)</details>',body,re.S)[1];main=body.replace(folded,'')
            for name in('nomor_pemasok','termin','referensi','pesan'):self.assertIn('name="'+name+'"',folded)
            for name in('pemasok','tanggal','item.0.nama','item.0.jumlah','item.0.satuan','item.0.harga'):self.assertIn('name="'+name+'"',main)
            self.assertEqual('Berlaku sampai'in body,kind=='penawaran');self.assertEqual(len(re.findall('name="berlaku_sampai"',body)),1);self.assertNotIn('Konversi ke Pesanan',body);self.assertNotIn('Hapus barang',body)
        v['raw'].update(termin='30 hari');self.assertIn('<details data-optional-details open>',ui.editor(uuid4(),v,dict(items=[],more=False),None))
        v['raw'].update(termin='');self.assertIn('<details data-optional-details open>',ui.editor(uuid4(),v,dict(items=[],more=False),None,error='Periksa referensi',field='referensi'))

    def test_blank_row_matches_a_server_row(self):
        import re
        from starlette.datastructures import FormData
        v=f.initial(uuid4(),'csrf');row,=re.findall('<template data-goods-blank>(.*?)</template>',ui.editor(uuid4(),v,dict(items=[],more=False),None),re.S)
        names={a['name']for t,a in Nodes(row.replace(ui.BLANK,'1')).tags if t in('input','textarea')};self.assertEqual(names,{'item.1.'+x for x in f.blank_item()})
        self.assertNotIn('data-goods-blank>',ui.editor(uuid4(),v,dict(items=[],more=False),None,uncertain=True))

    def test_escape_input_and_keep_original_request(self):
        v=f.initial(uuid4(),'csrf');v['raw']['item'][0]['nama']='<script>alert(1)</script>'
        body=ui.editor(uuid4(),v,dict(items=[],more=False),None);parsed=Nodes(body)
        value=next(a['value']for t,a in parsed.tags if t=='input'and a.get('name')=='item.0.nama')
        self.assertEqual(value,v['raw']['item'][0]['nama']);self.assertNotIn('<script>alert(1)</script>',body)
        self.assertEqual(next(a['value']for t,a in parsed.tags if a.get('name')=='permintaan'),v['permintaan'])

    def test_uncertain_save_freezes_visible_controls_and_preserves_retry(self):
        v=f.initial(uuid4(),'csrf');v['raw']['item'][0].update(nama='Mesin baru',harga='50000000')
        body=ui.editor(uuid4(),v,dict(items=[],more=False),None,uncertain=True);parsed=Nodes(body)
        wrapper=next(a for t,a in parsed.tags if t=='fieldset'and a.get('class')=='document-fields')
        self.assertIn('disabled',wrapper)
        values=[a for t,a in parsed.tags if t=='input'and a.get('name')=='item.0.harga']
        self.assertEqual(len(values),2);self.assertEqual(values[1]['type'],'hidden');self.assertEqual(values[1]['value'],'50000000')
        self.assertIn('/status/'+v['permintaan'],body);self.assertEqual(parsed.level,0)
        self.assertNotIn('data-lookup-next>'+ 'Pilihan',body)

if __name__=='__main__':unittest.main()

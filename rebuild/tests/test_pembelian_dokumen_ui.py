import unittest
from html.parser import HTMLParser
from uuid import uuid4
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
        v=f.initial(uuid4(),'csrf');body=ui.editor(uuid4(),v,dict(items=[],more=False));parsed=Nodes(body)
        names={a.get('name')for t,a in parsed.tags if t in('input','select','textarea')}
        self.assertIn('pemasok',names);self.assertIn('item.0.nama',names);self.assertIn('item.0.jumlah',names)
        self.assertNotIn('aset',names);self.assertNotIn('mode',names);self.assertNotIn('akun_aset',names)
        self.assertNotIn('/aset-tetap/baru',body);self.assertEqual(parsed.level,0);self.assertFalse(parsed.bad_close)
        self.assertIn('Pilihan pemasok berikutnya',body)

    def test_escape_input_and_keep_original_request(self):
        v=f.initial(uuid4(),'csrf');v['raw']['item'][0]['nama']='<script>alert(1)</script>'
        body=ui.editor(uuid4(),v,dict(items=[],more=False));parsed=Nodes(body)
        value=next(a['value']for t,a in parsed.tags if t=='input'and a.get('name')=='item.0.nama')
        self.assertEqual(value,v['raw']['item'][0]['nama']);self.assertNotIn('<script>alert(1)</script>',body)
        self.assertEqual(next(a['value']for t,a in parsed.tags if a.get('name')=='permintaan'),v['permintaan'])

    def test_uncertain_save_freezes_visible_controls_and_preserves_retry(self):
        v=f.initial(uuid4(),'csrf');v['raw']['item'][0].update(nama='Mesin baru',harga='50000000')
        body=ui.editor(uuid4(),v,dict(items=[],more=False),uncertain=True);parsed=Nodes(body)
        wrapper=next(a for t,a in parsed.tags if t=='fieldset'and a.get('class')=='document-fields')
        self.assertIn('disabled',wrapper)
        values=[a for t,a in parsed.tags if t=='input'and a.get('name')=='item.0.harga']
        self.assertEqual(len(values),2);self.assertEqual(values[1]['type'],'hidden');self.assertEqual(values[1]['value'],'50000000')
        self.assertIn('/status/'+v['permintaan'],body);self.assertEqual(parsed.level,0)
        self.assertNotIn('data-lookup-next>'+ 'Pilihan',body)

if __name__=='__main__':unittest.main()

"""Execute the actual JS presentation/date helpers with a minimal DOM, no browser."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import tagihan47_client as client


class InvoiceClientDelta(unittest.TestCase):
    def run_js(self,source):
        node=shutil.which('node')
        if not node:self.skipTest('Node runtime unavailable')
        result=subprocess.run([node,'--input-type=commonjs'],input=source,text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
        return json.loads(result.stdout)

    def render(self,snapshot,mode='langsung'):
        script=client.SCRIPT
        dom="""class Element {constructor(tag){this.tag=tag;this.children=[];this.attrs={};this.textContent='';}setAttribute(key,value){this.attrs[key]=value;}append(...children){this.children.push(...children);}replaceChildren(...children){this.children=children;}}
const document={createElement:tag=>new Element(tag)};
const impact=new Element('section');
const collect=element=>[element.textContent,...element.children.flatMap(collect)].filter(Boolean);
"""
        helpers=script[script.index('const node='):script.index('const main=')]
        meta=script[script.index('const meta='):script.index("for(const form of document.querySelectorAll('form[data-invoice-editor]')")]
        journal=script[script.index(' function journal('):script.index(' function render(')]
        render=script[script.index(' function render('):script.index(' function refreshSave(')]
        return self.run_js(dom+helpers+meta+journal+render+'\nconst mode='+json.dumps(mode)+';\nrender('+json.dumps(snapshot)+');\nconsole.log(JSON.stringify({text:collect(impact),tree:impact}));')

    def test_financial_correction_renders_before_after_without_second_stock_claim(self):
        result=self.render(dict(isian=dict(mode='langsung'),total_minor=2400000000,neto_minor=2400000000,
            ppn_minor=0,total_hpp_minor=1600000000,alokasi_dp_minor=0,sisa_piutang_minor=2400000000,
            sebelum=dict(total_minor=2500000000,sisa_minor=2500000000,kredit_minor=0),fisik_tindakan=False,
            expected_jurnal=dict(balik_01=[dict(akun='1201',nama='Piutang',debit=0,kredit=2500000000)])))
        text=' '.join(result['text'])
        self.assertIn('Sebelum perubahan',text);self.assertIn('Setelah perubahan disimpan',text)
        self.assertIn('Rp 25.000.000,00',text);self.assertIn('Rp 24.000.000,00',text)
        self.assertIn('tidak menggerakkan stok atau menghitung ulang HPP',text)
        self.assertNotIn('Stok keluar dan pendapatan dicatat sekali',text)
        self.assertIn('Pembalik jurnal asal 1',text);self.assertNotIn('balik_01',text)

    def test_physical_correction_is_inverse_and_replacement_not_a_second_sale(self):
        text=' '.join(self.render(dict(sebelum=dict(total_minor=1),fisik_tindakan=True,total_minor=2,
             expected_jurnal={}))['text'])
        self.assertIn('membalik efek asal lalu mencatat pengganti secara atomik',text)
        self.assertNotIn('Stok keluar dan pendapatan dicatat sekali',text)

    def test_new_direct_and_linked_invoice_keep_their_distinct_impacts(self):
        direct=' '.join(self.render(dict(total_minor=1,total_hpp_minor=0))['text'])
        self.assertIn('Stok keluar dan pendapatan dicatat sekali',direct)
        linked=' '.join(self.render(dict(isian=dict(mode='dari_pengiriman'),total_minor=1))['text'])
        self.assertIn('Stok, HPP dan pendapatan sumber tidak dicatat ulang',linked)

    def test_render_data_stays_in_text_nodes(self):
        hostile='<img src=x onerror=alert(1)>'
        result=self.render(dict(total_minor=1,expected_jurnal={'catat':[dict(akun=hostile,nama=hostile,debit=1,kredit=0)]}))
        self.assertIn(hostile,' '.join(result['text']))
        def tags(element):return[element['tag'],*(tag for child in element['children']for tag in tags(child))]
        self.assertNotIn('img',tags(result['tree']))
        self.assertNotIn('script',tags(result['tree']))

    def test_direct_tax_date_tracks_transaction_only_and_other_dates_remain(self):
        script=client.SCRIPT
        sync=script[script.index(' const syncTax='):script.index(' const signature=')]
        data=dict(tanggal='07-12-2026',tanggal_pajak='06-12-2026',kejadian_pajak='penyerahan',
                  jatuh_tempo='06-01-2027',tanggal_sumber='01-12-2026')
        source='const values='+json.dumps({key:dict(value=value)for key,value in data.items()})+';\nconst form={elements:{namedItem:name=>values[name]}};const mode="langsung";\n'+sync+'\nsyncTax();console.log(JSON.stringify(values));'
        result=self.run_js(source)
        self.assertEqual(result['tanggal_pajak']['value'],'07-12-2026')
        self.assertEqual(result['kejadian_pajak']['value'],'penyerahan')
        self.assertEqual(result['jatuh_tempo']['value'],'06-01-2027')
        self.assertEqual(result['tanggal_sumber']['value'],'01-12-2026')

    def test_linked_invoice_does_not_move_source_tax_date_without_price_event(self):
        script=client.SCRIPT;sync=script[script.index(' const syncTax='):script.index(' const signature=')]
        values={key:dict(value=value)for key,value in dict(tanggal='07-01-2027',tanggal_pajak='31-12-2026',
            kejadian_pajak='',alasan_penyesuaian='').items()}
        source='const values='+json.dumps(values)+';\nconst form={elements:{namedItem:name=>values[name]}};const mode="dari_pengiriman";\n'+sync+'\nsyncTax();console.log(JSON.stringify(values));'
        result=self.run_js(source)
        self.assertEqual(result['tanggal_pajak']['value'],'')
        self.assertEqual(result['kejadian_pajak']['value'],'')
        self.assertEqual(result['tanggal']['value'],'07-01-2027')


if __name__=='__main__':unittest.main()

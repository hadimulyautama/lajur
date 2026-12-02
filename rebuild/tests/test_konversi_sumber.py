"""Financial trace oracles, bounded HTML and access boundaries; runtime QA is separate."""
import copy,sys,unittest
from contextlib import nullcontext
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import konversi_sumber as trace,konversi_tampilan as view,konversi_web as routes
from app.sumber_biaya import source_url


def recorded(count=21,method='FIFO'):
    sources=[dict(jumlah='1',nilai=100,asal=dict(modul='pembelian',dokumen_asal=str(uuid4()),hari_asal='2026-11-01')) for _ in range(count)]
    material=dict(sku='QA-PK',nama='Bahan contoh',dasar='kg',jumlah_dasar=str(count),nilai=count*100,sumber=sources,
                  saldo=dict(jumlah=str(count),nilai=count*100),sesudah_jumlah='0',sesudah_nilai=0)
    s=dict(metode=method,gudang=dict(kode='QA-G1',nama='Gudang contoh'),bahan=[material],
           formula=dict(sku='QA-BERAS',nama='Beras',revisi=1),total_bahan=count*100,total_biaya=0,total_hasil=count*100,
           hasil=dict(material,sku='QA-BERAS',sesudah_jumlah=str(count),sesudah_nilai=count*100),biaya=[],jurnal=[])
    return dict(id=uuid4(),nomor='QA-K42',tanggal='2026-12-02',referensi='',waktu=datetime(2026,12,2,tzinfo=timezone.utc),jurnal=None,snapshot=s)


class Markup(HTMLParser):
    def __init__(self,html):super().__init__();self.forms=[];self.sources=0;self.links=[];self.feed(html)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form':self.forms.append(a)
        if tag=='li' and a.get('class')=='trace-source':self.sources+=1
        if tag=='a':self.links.append(a)


class TraceChecks(unittest.TestCase):
    def test_finance_oracles_exact_and_rounded(self):
        for minor,qty,expected in [('100','3','≈ Rp 0,333333'),('33','1','Rp 0,33'),('34','1','Rp 0,34'),('0','.000001','Rp 0'),('9007199254740993','.000001','Rp 90.071.992.547.409.930.000')]:
            self.assertEqual(trace.unit_cost(minor,qty),expected)
    def test_invalid_unit_cost_is_unknown_not_zero(self):
        for minor,qty in [(None,1),(1,0),(1,-1),('0.5',1),('NaN',1),(-1,1),(1,'abc')]:
            self.assertEqual(trace.unit_cost(minor,qty),trace.MISSING)
    def test_pagination_bounds_and_full_totals(self):
        row=recorded();a=trace.page(row);b=trace.page(row,page=2)
        self.assertEqual((Markup(a).sources,Markup(b).sources),(20,1))
        for html in (a,b):self.assertIn('21 kg · biaya teralokasi Rp 21',html)
        self.assertIn('Sumber 1–20 dari 21',a);self.assertIn('Sumber 21–21 dari 21',b)
        self.assertIn('bahan=1&amp;page=2',a);self.assertIn('bahan=1&amp;page=1',b)
        for material,page in [(0,1),(2,1),(1,0),(1,3)]:
            with self.assertRaises(trace.domain.Invalid):trace.selection(row,material,page)
    def test_changing_material_resets_page(self):
        row=recorded();row['snapshot']['bahan'].append(copy.deepcopy(row['snapshot']['bahan'][0]));row['snapshot']['bahan'][1]['sku']='QA-B'
        html=trace.page(row,material=2,page=2);form=Markup(html).forms[0]
        self.assertEqual(form['method'],'get');self.assertNotIn('name="page"',html);self.assertIn('aria-label="Pilih bahan"',html)
        self.assertIn('<option value="2" selected>QA-B',html);self.assertIn('bahan=2&amp;page=1',html)
    def test_no_write_or_snapshot_mutation(self):
        row=recorded();before=copy.deepcopy(row);html=trace.page(row)
        self.assertEqual(row,before);self.assertEqual([x['method'] for x in Markup(html).forms],['get'])
        self.assertNotIn('Simpan',html);self.assertNotIn('fingerprint',html)
    def test_average_does_not_claim_purchase_price(self):
        html=trace.page(recorded(1,'AVERAGE'))
        self.assertIn('Pool rata-rata bergerak',html);self.assertIn('Dokumen pembentuk pool',html)
        self.assertIn('bukan rincian seluruh pembelian',html);self.assertNotIn('Harga pembelian',html)
    def test_transition_and_missing_origins_not_fabricated(self):
        row=recorded(1);row['snapshot']['bahan'][0]['sumber'][0]['asal']={'modul':'peralihan'}
        html=trace.page(row);self.assertIn('Saldo biaya peralihan',html);self.assertIn('rincian pembelian atau lot historis tidak tersedia',html)
        self.assertIn(trace.MISSING,html);self.assertIn('/pengaturan',html)
        row['snapshot']['bahan'][0]['sumber'][0].pop('asal')
        self.assertIn('Dokumen terkait: '+trace.MISSING,trace.page(row))
    def test_transfer_uses_financial_date(self):
        row=recorded(1);source=row['snapshot']['bahan'][0]['sumber'][0];ident=str(uuid4());source['asal'].update(modul='transfer',dokumen_asal=ident)
        html=trace.page(row);self.assertIn('01-11-2026',html);self.assertIn('/persediaan/transfer/'+ident,html)
        self.assertIn('Tanggal dasar biaya',html);self.assertIn('tanggal dasar biaya dapat berbeda',html)
    def test_inconsistent_sources_raise_visible_warning(self):
        row=recorded();row['snapshot']['bahan'][0]['sumber'][-1]['nilai']=101
        self.assertIn('role="alert"',trace.page(row));self.assertIn('tidak cocok',trace.page(row,page=2))
    def test_missing_sources_are_not_zero(self):
        row=recorded(1);row['snapshot']['bahan'][0]['sumber']=[]
        html=trace.page(row);self.assertIn('Rincian sumber biaya tidak tersedia',html);self.assertIn('biaya teralokasi Rp 1',html)
        self.assertEqual(Markup(html).sources,0)
    def test_link_whitelist_and_html_escape(self):
        for origin in [{'modul':'javascript:','dokumen_asal':str(uuid4())},{'modul':'konversi','dokumen_asal':'../../outside'}]:
            self.assertIsNone(source_url({'asal':origin}))
        row=recorded(1);row['nomor']='<script>bad()</script>';row['snapshot']['bahan'][0]['sku']='"><img src=x onerror=bad()>'
        html=trace.page(row);self.assertNotIn('<script>bad()',html);self.assertNotIn('<img src=x',html);self.assertIn('&lt;script&gt;',html)
    def test_posted_detail_links_without_unbounded_source_rows(self):
        row=recorded(1001);html=view.detail(row)
        self.assertIn('/'+str(row['id'])+'/sumber',html);self.assertNotIn('<summary>Dasar biaya bahan</summary>',html)
        self.assertLess(len(html),12000)
    def test_read_route_uses_session_principal_snapshot_and_no_writer(self):
        row=recorded(1);active=(uuid4(),uuid4(),'csrf');connection=object();seen=[]
        def stream(title,session,request,load,scaffold,**kwargs):
            self.assertNotIn('Memuat',scaffold);self.assertIn('Kembali ke konversi',scaffold)
            return load()
        with patch.object(routes,'session_for',return_value=active),patch.object(routes.web,'_stream_page',side_effect=stream),patch.object(routes.web,'_principal',return_value=nullcontext(connection)) as principal,patch.object(routes,'available',return_value=True),patch.object(routes.domain,'source',return_value=row) as source:
            html=routes.cost_sources(SimpleNamespace(),row['id'],1,1)
            principal.assert_called_once_with(active,read_snapshot=True);source.assert_called_once_with(connection,row['id'])
            self.assertIn('QA-K42',html)
    def test_no_cross_company_row_leak(self):
        with patch.object(routes,'session_for',return_value=(uuid4(),uuid4(),'csrf')),patch.object(routes.web,'_stream_page',side_effect=lambda title,session,request,load,*a,**k:load()),patch.object(routes.web,'_principal',return_value=nullcontext(object())),patch.object(routes,'available',return_value=True),patch.object(routes.domain,'source',return_value=None):
            with self.assertRaises(routes.HTTPException) as error:routes.cost_sources(SimpleNamespace(),uuid4(),1,1)
            self.assertEqual(error.exception.status_code,404)

if __name__=='__main__':unittest.main()

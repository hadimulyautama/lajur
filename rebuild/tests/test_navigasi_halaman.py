"""Navigation contracts: moving between pages must not masquerade as tabs."""
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
import sys,unittest,os
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from uuid import uuid4
from contextlib import nullcontext
from types import SimpleNamespace
from app import web
from app import navigasi_halaman as ui,penjualan_navigasi as sales
from app import persediaan_web,pembelian_web,konversi_tampilan,penjualan_barang_tampilan
from app import produk_web,biaya_nav,jurnal_umum_tampilan,jurnal_berulang_tampilan

class Tree(HTMLParser):
    def __init__(self,html):
        super().__init__();self.links=[];self.roles=[];self.currents=[];self.tags=[];self.navs=[];self._nav=None;self.feed(html)
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs);self.tags.append(tag)
        if tag=='nav':
            self._nav=dict(label=attrs.get('aria-label'),links=[],currents=[],text=[]);self.navs.append(self._nav)
        if tag=='a':
            self.links.append(attrs.get('href'))
            if self._nav is not None:self._nav['links'].append(attrs.get('href'))
        if 'role'in attrs:self.roles.append(attrs['role'])
        if attrs.get('aria-current')=='page':
            self.currents.append(tag)
            if self._nav is not None:self._nav['currents'].append(tag)
    def handle_data(self,data):
        if self._nav is not None:self._nav['text'].append(data)
    def handle_endtag(self,tag):
        if tag=='nav':self._nav=None

class NavigationContracts(unittest.TestCase):
    def test_inventory_navigation_separates_stock_settings_and_report(self):
        primary={'stok':'/persediaan/stok','transfer':'/persediaan/transfer'}
        setup={'gudang':'/persediaan/gudang','barang':'/persediaan/barang','saldo-awal':'/persediaan/saldo-awal'}
        for active in (*primary,*setup):
            with self.subTest(active=active):
                html=persediaan_web.header(active);tree=Tree(html)
                self.assertEqual({n['label']for n in tree.navs},{'Persediaan','Pengaturan Persediaan'})
                main=next(n for n in tree.navs if n['label']=='Persediaan')
                settings=next(n for n in tree.navs if n['label']=='Pengaturan Persediaan')
                self.assertEqual(set(main['links']),{v for k,v in primary.items()if k!=active})
                self.assertEqual(set(settings['links']),{v for k,v in setup.items()if k!=active})
                self.assertEqual(tree.currents,['span'])
                self.assertNotIn('tab',tree.roles);self.assertNotIn('tablist',tree.roles)
                self.assertNotIn('/persediaan/kartu-stok',tree.links)
                self.assertNotIn('inventory-tabs',html)
        # General stock reports retain their own Laporan shell, not operational tabs.
        self.assertEqual(Tree(persediaan_web.header('kartu-stok')).navs,[])

    def test_purchase_navigation_keeps_one_canonical_registry(self):
        from app.pembelian_navigasi67 import destinations
        expected=destinations()
        html=pembelian_web.header('tagihan');tree=Tree(html)
        self.assertEqual(tree.links,[url for _,url,_ in expected])
        self.assertNotIn('/pembelian',tree.links)
        self.assertNotIn('/pembelian/utang',tree.links)
        self.assertNotIn('/persediaan/kartu-stok',tree.links)
        self.assertEqual(tree.currents,['a'])
        self.assertIn('data-purchase-stage="tagihan" aria-current="page"',html)
        self.assertNotIn('tab',tree.roles);self.assertNotIn('tablist',tree.roles)
        report=Tree(pembelian_web.header('utang'))
        self.assertEqual(report.navs,[]);self.assertEqual(report.links,[])

    def test_invoice_types_remain_siblings_and_reports_stay_in_catalogue(self):
        destinations={'jasa':'/penjualan','barang':'/penjualan/barang'}
        labels={'jasa':'Faktur Jasa','barang':'Faktur Barang'}
        for renderer in (sales.header,penjualan_barang_tampilan.header):
            for active in destinations:
                with self.subTest(renderer=renderer.__module__,active=active):
                    html=renderer(active);tree=Tree(html)
                    self.assertNotIn('Laporan Penjualan',{n['label']for n in tree.navs})
                    types=next(n for n in tree.navs if n['label']=='Jenis Tagihan')
                    self.assertEqual(set(types['links']),{v for k,v in destinations.items()if k!=active})
                    self.assertEqual(types['currents'],['span'])
                    self.assertIn('<span aria-current="page">'+labels[active]+'</span>',html)
                    for label in labels.values():self.assertIn(label,''.join(types['text']))
                    self.assertNotIn('/penjualan/piutang',tree.links)
                    self.assertNotIn('tab',tree.roles);self.assertNotIn('tablist',tree.roles)
            self.assertEqual(Tree(renderer('piutang')).navs,[])

    def test_conversion_header_only_navigates_to_settings(self):
        html=konversi_tampilan.header();tree=Tree(html)
        self.assertEqual(tree.links,['/manufaktur/konversi/pengaturan'])
        self.assertNotIn('inventory-tabs',html)
        self.assertEqual(konversi_tampilan.header('pengaturan'),konversi_tampilan.STYLE+'<div class="inventory"></div>')

    def test_catalog_keeps_unit_management_and_add_without_manufacturing_shortcut(self):
        html=produk_web.product_filters('','semua','aktif');tree=Tree(html)
        self.assertIn('/produk/baru',tree.links);self.assertIn('/produk/satuan',tree.links)
        self.assertNotIn('/manufaktur',tree.links)

    def test_manual_actions_keep_add_and_optional_schedule_not_general_list(self):
        with patch.dict(os.environ,{'LAJUR_JURNAL_BERULANG_ENABLED':'1'}):
            tree=Tree(jurnal_umum_tampilan.list_actions())
        self.assertIn('/jurnal-manual/baru',tree.links)
        self.assertIn('/jurnal-umum/berulang',tree.links)
        self.assertNotIn('/jurnal-umum',tree.links)
        with patch.dict(os.environ,{'LAJUR_JURNAL_BERULANG_ENABLED':'0'}):
            self.assertNotIn('/jurnal-umum/berulang',Tree(jurnal_umum_tampilan.list_actions()).links)

    def test_legacy_payment_choices_are_page_links_not_a_payment_toggle(self):
        tree=Tree(biaya_nav.choice('sekarang',True))
        self.assertEqual(tree.links,['/biaya-terutang/baru'])
        self.assertEqual(tree.currents,['span'])
        self.assertEqual(biaya_nav.choice('sekarang',False),'')

    def test_legacy_posting_form_has_cancel_but_canonical_detail_does_not(self):
        row=dict(id=uuid4(),referensi='Draf',tanggal=None,baris=[dict(akun='A',debit=100,kredit=0),dict(akun='B',debit=0,kredit=100)],revisi=1,jurnal_id=None)
        html=jurnal_umum_tampilan.legacy_detail(row,csrf='fixture',company=uuid4(),posting_enabled=True)
        self.assertIn('<a href="/jurnal-manual">Batal</a>',html)
        self.assertIn('method="post"',html)
        row['jurnal_id']=uuid4()
        html=jurnal_umum_tampilan.legacy_detail(row,csrf='fixture',company=uuid4(),posting_enabled=True)
        self.assertNotIn('/jurnal-manual',Tree(html).links)
        self.assertNotIn('<form',html)

    def test_legacy_compatibility_cancel_is_present_only_while_posting(self):
        class C:
            def __init__(self,posted):self.rows=iter([('Draf',[dict(akun='A',debit=100,kredit=0),dict(akun='B',debit=0,kredit=100)],1),posted])
            def execute(self,*args):return self
            def fetchone(self):return next(self.rows)
        for posted in (None,(uuid4(),)):
            with patch.dict(os.environ,{'LAJUR_JURNAL_MANUAL_ENABLED':'0'}),patch.object(web,'_session',return_value=('a','b','c')),patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_principal',return_value=nullcontext(C(posted))),patch.object(web,'_page',side_effect=lambda title,body,session:body):
                html=web.draft_detail(SimpleNamespace(cookies={}),uuid4())
            self.assertEqual('<a href="/draf">Batal</a>'in html,posted is None)
            self.assertEqual('<form'in html,posted is None)

    def test_labels_and_urls_are_escaped_without_client_navigation_or_script(self):
        html=ui.halaman('Halaman <uji>',[('a','/path?q="&x=1','Ke <halaman>')])
        self.assertIn('Halaman &lt;uji&gt;',html);self.assertIn('/path?q=&quot;&amp;x=1',html)
        self.assertNotIn('<script',html);self.assertNotIn('onclick',html)
        self.assertEqual(Tree(html).links,['/path?q="&x=1'])
        self.assertNotIn('→',html)

if __name__=='__main__':unittest.main()

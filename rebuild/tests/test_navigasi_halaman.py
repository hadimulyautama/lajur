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
    def test_each_inventory_section_is_a_full_page_with_current_label(self):
        for active in ('gudang','barang','saldo-awal','transfer','kartu-stok'):
            with self.subTest(active=active):
                html=persediaan_web.header(active);tree=Tree(html)
                self.assertIn('Halaman Persediaan',html)
                self.assertNotIn('/persediaan/'+active,tree.links)
                self.assertNotIn('/persediaan/gudang',tree.links) # Sidebar /persediaan redirects here.
                expected={'/persediaan/'+k for k in ('barang','saldo-awal','transfer','kartu-stok') if k!=active}
                self.assertTrue(expected.issubset(set(tree.links)))
                self.assertNotIn('tab',tree.roles);self.assertNotIn('tablist',tree.roles)
                self.assertNotIn('inventory-tabs',html)
                self.assertTrue(all(tag=='span'for tag in tree.currents))

    def test_purchase_root_alias_is_not_repeated_from_supplier_report(self):
        for active in ('tagihan','utang'):
            html=pembelian_web.header(active);tree=Tree(html)
            self.assertNotIn('/pembelian',tree.links);self.assertNotIn('/pembelian/tagihan',tree.links)
            self.assertNotIn('/persediaan/kartu-stok',tree.links)
            if active=='tagihan':self.assertIn('/pembelian/utang',tree.links)

    def test_sales_invoice_types_and_reports_are_separate_page_navigation(self):
        destinations={'jasa':'/penjualan','barang':'/penjualan/barang','piutang':'/penjualan/piutang'}
        labels={'jasa':'Faktur Jasa','barang':'Faktur Barang','piutang':'Umur Piutang'}
        for renderer in (sales.header,penjualan_barang_tampilan.header):
            for active in destinations:
                with self.subTest(renderer=renderer.__module__,active=active):
                    html=renderer(active);tree=Tree(html)
                    self.assertEqual({n['label']for n in tree.navs},{'Jenis Tagihan','Laporan Penjualan'})
                    types=next(n for n in tree.navs if n['label']=='Jenis Tagihan')
                    reports=next(n for n in tree.navs if n['label']=='Laporan Penjualan')
                    self.assertEqual(set(types['links']),{destinations[k]for k in ('jasa','barang')if k!=active})
                    self.assertEqual(reports['links'],[]if active=='piutang'else[destinations['piutang']])
                    self.assertEqual(types['currents'],['span']if active in('jasa','barang')else[])
                    self.assertEqual(reports['currents'],['span']if active=='piutang'else[])
                    self.assertEqual(tree.currents,['span'])
                    self.assertIn('<span aria-current="page">'+labels[active]+'</span>',html)
                    for label in ('Faktur Jasa','Faktur Barang'):self.assertIn(label,''.join(types['text']))
                    self.assertNotIn('Umur Piutang',''.join(types['text']))
                    self.assertIn('Umur Piutang',''.join(reports['text']))
                    self.assertNotIn('Faktur Jasa',''.join(reports['text']))
                    self.assertNotIn('Faktur Barang',''.join(reports['text']))
                    self.assertNotIn('tab',tree.roles);self.assertNotIn('tablist',tree.roles)
                    self.assertNotIn('/persediaan/kartu-stok',tree.links)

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
        self.assertIn('aria-hidden="true">→',html)

if __name__=='__main__':unittest.main()

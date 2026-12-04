"""Navigation contracts: moving between pages must not masquerade as tabs."""
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
import sys,unittest,os
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import navigasi_halaman as ui
from app import persediaan_web,pembelian_web,konversi_tampilan,penjualan_barang_tampilan
from app import produk_web,biaya_nav,jurnal_umum_tampilan,jurnal_berulang_tampilan

class Tree(HTMLParser):
    def __init__(self,html):
        super().__init__();self.links=[];self.roles=[];self.currents=[];self.tags=[];self.feed(html)
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs);self.tags.append(tag)
        if tag=='a':self.links.append(attrs.get('href'))
        if 'role'in attrs:self.roles.append(attrs['role'])
        if attrs.get('aria-current')=='page':self.currents.append(tag)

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

    def test_sales_sections_leave_sidebar_and_cross_module_destinations_out(self):
        html=penjualan_barang_tampilan.header();tree=Tree(html)
        self.assertIn('Halaman Penjualan',html)
        self.assertNotIn('/penjualan',tree.links)
        self.assertNotIn('/penjualan/barang',tree.links)
        self.assertIn('/penjualan/piutang',tree.links)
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

    def test_labels_and_urls_are_escaped_without_client_navigation_or_script(self):
        html=ui.halaman('Halaman <uji>',[('a','/path?q="&x=1','Ke <halaman>')])
        self.assertIn('Halaman &lt;uji&gt;',html);self.assertIn('/path?q=&quot;&amp;x=1',html)
        self.assertNotIn('<script',html);self.assertNotIn('onclick',html)
        self.assertIn('aria-hidden="true">→',html)

if __name__=='__main__':unittest.main()

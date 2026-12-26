"""Menu entries replaced by tabs, and Beranda as the normal first page."""
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
import os,re,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya69_tampilan,biaya_dimuka_tampilan,header_navigasi,sidebar,web
FLAGS=('LAJUR_POSTING_ENABLED','LAJUR_PRODUK_ENABLED','LAJUR_PERSEDIAAN_ENABLED','LAJUR_MANUFAKTUR_ENABLED','LAJUR_BIAYA_DIMUKA_ENABLED','LAJUR_BIAYA_BERULANG_ENABLED')

def page(path,*,off=(),frontend=False):
    conn=MagicMock();conn.execute.return_value.fetchone.return_value=('QA','qa@example.invalid',1)
    flags={name:'0'if name in off else'1'for name in FLAGS}
    with patch.dict(os.environ,flags),patch.object(web.db,'identitas',return_value=nullcontext(conn)),header_navigasi.page_context(path):
        return web._page('Halaman QA','ISI',('actor','company','csrf'),frontend_header=frontend).body.decode()
def menu(body):return re.findall(r'href="([^"]+)"',re.search(r'<nav id="main-navigation".*?</nav>',body,re.S)[0])
def tabs(body):
    found=re.search(r'<nav class="manufacturing-sections".*?</nav>',body,re.S)
    return re.findall(r'<a href="([^"]+)"( aria-current="page")?>',found[0])if found else[]

class MenuTests(unittest.TestCase):
    def test_redundant_entries_leave_the_menu(self):
        links=menu(page('/beranda'))
        self.assertIn('/biaya',links);self.assertIn('/manufaktur',links)
        self.assertNotIn('/biaya-dibayar-di-muka',links);self.assertNotIn('/manufaktur/konversi',links)
    def test_conversion_stays_reachable_on_every_manufacturing_page(self):
        for path,current in(('/manufaktur',0),('/manufaktur/baru',0),('/manufaktur/konversi',1),('/manufaktur/konversi/baru',1),('/manufaktur/konversi/pengaturan',1)):
            for frontend in(False,True):
                with self.subTest(path=path,frontend=frontend):
                    body=page(path,frontend=frontend);found=tabs(body)
                    self.assertEqual([a for a,_ in found],['/manufaktur','/manufaktur/konversi'])
                    self.assertEqual([bool(b)for _,b in found],[current==0,current==1])
                    self.assertLess(body.index('<main id="main-content"'),body.index('<nav class="manufacturing-sections"'))
    def test_tabs_follow_module_availability_and_page(self):
        self.assertEqual(tabs(page('/manufaktur',off=('LAJUR_PERSEDIAAN_ENABLED',))),[])
        self.assertEqual(tabs(page('/manufaktur/konversi',off=('LAJUR_MANUFAKTUR_ENABLED',))),[])
        self.assertEqual(tabs(page('/beranda')),[]);self.assertEqual(tabs(page('/produk')),[])
    def test_expense_tabs_follow_enabled_modules(self):
        def links(active,**flags):
            with patch.dict(os.environ,{'LAJUR_BIAYA_BERULANG_ENABLED':'1','LAJUR_BIAYA_DIMUKA_ENABLED':'1',**flags}):
                return re.findall(r'<a href="([^"]+)"( aria-current="page")?',biaya69_tampilan.tabs(active))
        for n,active in enumerate(('biaya','berulang','dimuka')):
            found=links(active);self.assertEqual([a for a,_ in found],['/biaya','/biaya/berulang','/biaya-dibayar-di-muka'])
            self.assertEqual([i for i,(_,b)in enumerate(found)if b],[n])
        self.assertEqual([a for a,_ in links('biaya',LAJUR_BIAYA_DIMUKA_ENABLED='0')],['/biaya','/biaya/berulang'])
    def test_prepaid_list_keeps_its_routes_inside_the_expense_tabs(self):
        body=biaya_dimuka_tampilan.listing([],{},1)
        self.assertIn('href="/biaya-dibayar-di-muka" aria-current="page"',body);self.assertIn('href="/biaya-dibayar-di-muka/baru"',body)
        self.assertIn("path.startsWith('/biaya-dibayar-di-muka/'))path='/biaya'",sidebar.NAVIGATION_SCRIPT)
    def test_expense_tab_lists_have_no_back_button_but_their_pages_do(self):
        ident='11111111-1111-4111-8111-111111111111'
        for base in('/biaya/berulang','/biaya-dibayar-di-muka'):
            for tail,hidden in(('',True),('/baru',False),('/'+ident,False)):
                with self.subTest(path=base+tail),header_navigasi.page_context(base+tail):
                    back=re.search(r'<a id="page-back"[^>]*>',header_navigasi.page_header('X'))[0]
                    self.assertEqual(back.endswith(' hidden>'),hidden)
    def back_hidden(self,path,query=''):
        with header_navigasi.page_context(path):
            token=header_navigasi._header_query.set(query)
            try:return bool(re.search(r'<a id="page-back"[^>]* hidden>',header_navigasi.page_header('X')))
            finally:header_navigasi._header_query.reset(token)
    def test_purchase_and_conversion_tabs_follow_the_same_back_rule(self):
        for path,query in(('/pembelian','tab=penawaran'),('/pembelian','tab=pemesanan'),('/pembelian-aset',''),('/pembelian-aset','tab=tagihan'),('/manufaktur/konversi','')):
            with self.subTest(path=path,query=query):self.assertTrue(self.back_hidden(path,query))
        for path in('/pembelian/baru','/pembelian-aset/baru','/manufaktur/konversi/baru','/manufaktur/konversi/pengaturan','/manufaktur/baru'):
            with self.subTest(path=path):self.assertFalse(self.back_hidden(path))
        self.assertIn('if(categoryBack){back.href=fallback;return;}',header_navigasi.SCRIPT)
    def test_asset_purchase_tab_offers_only_its_own_start_and_history(self):
        from app.pembelian_aset65_web import _listing_actions
        expected=dict(penawaran=['/pembelian-aset/baru?jenis=penawaran','/penawaran-aset'],pemesanan=['/pembelian-aset/baru?jenis=pesanan'],penerimaan=[],tagihan=['/pembelian-aset/baru?jenis=pembelian','/pembelian-aset/riwayat'])
        for tab,links in expected.items():
            with self.subTest(tab=tab):self.assertEqual(re.findall('href="([^"]+)"',_listing_actions(tab)),links)
    def test_purchase_categories_are_tabs_only_when_both_are_available(self):
        rows=[dict(id='inventory',href='/pembelian?tab=penawaran',label='Barang Persediaan'),dict(id='fixed_asset',href='/pembelian-aset',label='Aset Tetap')]
        def tabs(path,rows=rows):
            with header_navigasi.page_context(path),patch('app.purchase_entry221.options',return_value=rows):return header_navigasi.purchase_sections()
        for path,active in(('/pembelian','/pembelian?tab=penawaran'),('/pembelian/tagihan','/pembelian?tab=penawaran'),('/pembelian/penyelesaian/tagihan','/pembelian?tab=penawaran'),('/pembelian/penyelesaian/baru/asset_receipt/x','/pembelian-aset'),('/pembelian-aset','/pembelian-aset'),('/pembelian-aset/baru','/pembelian-aset'),('/penawaran-aset','/pembelian-aset')):
            with self.subTest(path=path):
                html=tabs(path);self.assertEqual(html.count('aria-current'),1);self.assertIn('href="'+active+'" aria-current="page"',html)
        for path in('/pembelian/utang','/penjualan','/persediaan','/aset-tetap'):self.assertEqual(tabs(path),'')
        self.assertEqual(tabs('/pembelian',rows[:1]),'')
        with patch('app.purchase_entry221.options',return_value=rows):
            self.assertEqual(page('/pembelian-aset').count('aria-label="Jenis Pembelian"'),1)
            self.assertEqual(page('/pembelian/tagihan',frontend=True).count('aria-label="Jenis Pembelian"'),0)
            from app import pembelian_navigasi67
            with header_navigasi.page_context('/pembelian/penyelesaian/tagihan'):shell=pembelian_navigasi67.shell('tagihan')
        self.assertLess(shell.index('class="page-location"'),shell.index('aria-label="Jenis Pembelian"'));self.assertLess(shell.index('aria-label="Jenis Pembelian"'),shell.index('data-purchase-navigation'))
    def test_sidebar_places_purchasing_after_sales_and_journal_after_assets(self):
        source=(Path(web.__file__)).read_text()
        self.assertIn('+sales_nav+purchase_nav+expense_nav+ledger_nav+contact_nav+product_nav+inventory_nav+journal_nav+tax_nav',source)
    def test_recurring_origin_never_pushes_expense_tabs_down(self):
        from datetime import date
        from uuid import uuid4
        from app import dokumen_biaya_draf_web as screen
        ident=uuid4();row=('BY-QA',date(2026,12,20),'QA',None,None,uuid4())
        html=screen._posted(row,ident,[],[],origin='<p class="panel">ASAL-QA</p>')
        self.assertLess(html.index('<nav class="biaya-module-nav"'),html.index('ASAL-QA'));self.assertLess(html.index('<h2>BY-QA'),html.index('ASAL-QA'))
    def test_heading_row_keeps_one_height_with_or_without_back(self):
        self.assertIn('min-width:0;min-height:44px}.page-location nav',header_navigasi.STYLE)
    def test_manufacturing_heading_is_always_above_its_tabs(self):
        for path in('/manufaktur','/manufaktur/baru','/manufaktur/konversi','/manufaktur/konversi/baru'):
            for frontend in(False,True):
                with self.subTest(path=path,frontend=frontend):
                    body=page(path,frontend=frontend)
                    self.assertEqual(body.count('<div class="page-location"'),1)
                    self.assertLess(body.index('<div class="page-location"'),body.index('<nav class="manufacturing-sections"'))
        self.assertNotIn('<div class="page-location"',page('/beranda',frontend=True))
    def test_tab_pages_name_their_menu_as_parent(self):
        for path,parent in(('/biaya-dibayar-di-muka','/biaya'),('/manufaktur/konversi','/manufaktur')):
            with header_navigasi.page_context(path):body=header_navigasi.page_header('X')
            self.assertIn('data-nav-back href="'+parent+'"',body)
        with header_navigasi.page_context('/biaya-dibayar-di-muka/baru'):body=header_navigasi.page_header('X')
        self.assertIn('data-nav-back href="/biaya-dibayar-di-muka"',body)

class HomeTests(unittest.TestCase):
    def target(self,company,available=True):
        reader=MagicMock();reader.execute.return_value.fetchone.return_value=(1,)if available else None
        with patch.object(web,'_session',return_value=('actor',company,'hash')),patch.object(web.identity_stream116,'reader',return_value=nullcontext(reader)):
            return web.login_form(SimpleNamespace()).headers['location']
    def test_active_session_opens_beranda_or_company_choice(self):
        self.assertEqual(self.target('company'),'/beranda')
        self.assertEqual(self.target(None),'/perusahaan');self.assertEqual(self.target('company',False),'/perusahaan')
    def test_company_choice_opens_beranda(self):
        conn=MagicMock();conn.execute.return_value.fetchone.return_value=('hash',)
        request=SimpleNamespace(cookies={'lajur_session':'x'*43})
        with patch.object(web,'_session',return_value=('actor',None,'hash')),patch.object(web,'_csrf'),patch.object(web.db,'identitas',return_value=nullcontext(conn)):
            self.assertEqual(web.select_company(request,'company','csrf').headers['location'],'/beranda')
    def login(self,companies):
        conn=MagicMock()
        def query(sql,args=()):
            result=MagicMock()
            if 'count(*)'in sql:result.fetchone.return_value=(0,)
            elif 'SELECT jumlah'in sql:result.fetchone.return_value=None
            elif 'INSERT INTO lajur.percobaan_login'in sql:result.fetchone.return_value=(1,)
            elif 'FROM lajur.pengguna'in sql:result.fetchone.return_value=('actor','stored')
            elif 'ORDER BY c.id LIMIT 2'in sql:result.fetchall.return_value=[(c,)for c in companies]
            return result
        conn.execute.side_effect=query
        with patch.object(web,'_login_csrf'),patch.object(web.db,'identitas',return_value=nullcontext(conn)),patch.object(web.sandi,'cocok',return_value=True):
            return web.login(SimpleNamespace(),'qa@example.invalid','x','csrf').headers['location']
    def test_password_login_opens_beranda_or_company_choice(self):
        self.assertEqual(self.login(['a']),'/beranda');self.assertEqual(self.login(['a','b']),'/perusahaan')

if __name__=='__main__':unittest.main()

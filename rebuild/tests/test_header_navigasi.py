"""Header route/stream context contracts, no database writes."""
import asyncio,sys,unittest,re
from html.parser import HTMLParser
from types import SimpleNamespace
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import header_navigasi as h

class Routes(unittest.TestCase):
    def test_real_parent_for_nested_correction_and_no_identifier_label(self):
        a,b=str(uuid4()),str(uuid4())
        root,crumbs=h.route('/penjualan/'+a+'/penerimaan/'+b+'/koreksi')
        self.assertEqual(root,'/penjualan')
        self.assertEqual(crumbs[-2:], [('/penjualan/'+a,'Detail'), ('','Koreksi Penerimaan')])
        self.assertFalse(any(a in label or b in label for _,label in crumbs))
    def test_roots_have_no_fake_home_or_back(self):
        token=h._request.set(('/biaya','GET',''))
        try:
            html=h.page_header('Biaya')
            self.assertIn('aria-current="page">Biaya',html)
            self.assertIn(' hidden>',html)
            self.assertNotIn('href="/login"',html)
        finally:h._request.reset(token)
    def test_page_title_escapes_once_and_back_keeps_an_accessible_name(self):
        token=h._request.set(('/biaya/dokumen/baru','GET',''))
        try:
            html=h.page_header('<script>title</script> & biaya')
            class Headings(HTMLParser):
                def __init__(self):
                    super().__init__();self.headings=[];self.current=None
                def handle_starttag(self,tag,attrs):
                    if tag=='h1':self.current=[]
                def handle_data(self,data):
                    if self.current is not None:self.current.append(data)
                def handle_endtag(self,tag):
                    if tag=='h1'and self.current is not None:
                        self.headings.append(''.join(self.current));self.current=None
            parsed=Headings();parsed.feed(html)
            self.assertEqual(parsed.headings,['<script>title</script> & biaya'])
            self.assertIn('&lt;script&gt;title&lt;/script&gt; &amp; biaya</h1>',html)
            self.assertNotIn('<script>title</script>',html)
            self.assertIn('aria-label="Kembali"',html)
            self.assertIn('data-nav-back href="/biaya"',html)
        finally:h._request.reset(token)
    def test_validation_uses_safe_get_context(self):
        token=h._request.set(('/jurnal-manual/'+str(uuid4())+'/buat','POST','/jurnal-manual/baru'))
        try:
            self.assertEqual(h.logical_path(),'/jurnal-manual/baru')
            self.assertIn('data-navigation-path="/jurnal-manual/baru"',h.page_header('Tambah'))
        finally:h._request.reset(token)
    def test_escaping_and_real_account_actions(self):
        html=h.toolbar('<bad>','a<b@example.invalid','',[('Biaya','/biaya/dokumen/baru')])
        self.assertIn('&lt;bad&gt;',html);self.assertNotIn('<bad>',html)
        self.assertIn('a&lt;b@example.invalid',html)
        self.assertNotIn('/profil',html);self.assertNotIn('English',html)
        self.assertIn('role="switch"',html)
    def test_nested_sales_choice(self):
        html=h.toolbar('Perusahaan','a@example.invalid','',[('Jual',(('Faktur Jasa','/penjualan/baru'),('Faktur Barang','/penjualan/barang/baru')))])
        self.assertIn('/penjualan/barang/baru',html);self.assertIn('Faktur Jasa',html)

class RecurringExpenseNavigation(unittest.TestCase):
    def setUp(self):self.ident='10000000-0000-0000-0000-000000000001';self.base='/biaya/berulang'
    def test_collection_has_biaya_parent_and_own_current_label(self):
        self.assertEqual(h.route(self.base),('/biaya',[('/biaya','Biaya'),('','Biaya Berulang')]))
    def test_detail_and_new_document_back_to_collection(self):
        base=[('/biaya','Biaya'),(self.base,'Biaya Berulang')]
        self.assertEqual(h.route(self.base+'/'+self.ident),('/biaya',base+[('','Detail')]))
        self.assertEqual(h.route(self.base+'/'+self.ident,'Tambah Biaya Berulang'),('/biaya',base+[('','Tambah')]))
        self.assertEqual(h.route(self.base+'/baru'),('/biaya',base+[('','Tambah')]))
    def test_generic_save_error_title_is_form_without_assuming_a_saved_document(self):
        root,crumbs=h.route(self.base+'/'+self.ident,'Biaya Berulang')
        self.assertEqual(root,'/biaya');self.assertEqual(crumbs[-1],('','Formulir'))
        self.assertEqual([url for url,label in crumbs if url],['/biaya',self.base])
        self.assertEqual(h.route(self.base+'/'+self.ident,'Detail Biaya Berulang')[1][-1],('','Detail'))
    def test_edit_and_explicit_status_actions_return_to_exact_detail(self):
        for suffix,current in(('/ubah','Ubah'),('/tindakan/jeda','Jeda jadwal'),('/tindakan/aktifkan','Lanjutkan jadwal'),('/tindakan/hapus','Hapus jadwal'),('/pratinjau','Periksa jadwal')):
            root,crumbs=h.route(self.base+'/'+self.ident+suffix)
            self.assertEqual(root,'/biaya');self.assertEqual(crumbs[-2:],[(self.base+'/'+self.ident,'Detail'),('',current)])
            self.assertFalse(any(self.ident in label for path,label in crumbs))
    def test_invalid_identity_or_action_never_generates_document_or_mutating_link(self):
        for path in(self.base+'/not-uuid/ubah',self.base+'/'+self.ident+'/tindakan/reset',self.base+'/'+self.ident+'/simpan',self.base+'/%2e%2e/ubah'):
            root,crumbs=h.route(path)
            self.assertEqual(root,'/biaya');self.assertEqual(crumbs[-1],('','Halaman tidak dikenal'))
            self.assertEqual([url for url,label in crumbs if url],['/biaya',self.base])
    def test_breadcrumb_back_parent_is_collection_or_exact_detail(self):
        for suffix,expected in(('',self.base),('/ubah',self.base+'/'+self.ident),('/tindakan/jeda',self.base+'/'+self.ident)):
            token=h._request.set((self.base+'/'+self.ident+suffix,'GET',''))
            try:
                html=h.page_header('Biaya Berulang')
                self.assertIn('data-nav-back href="'+expected+'"',html)
                self.assertIn('aria-current="page"',html)
            finally:h._request.reset(token)
    def test_existing_expense_and_other_module_routes_are_unchanged(self):
        for path,expected in(
            ('/biaya',('/biaya',[('','Biaya')])),
            ('/biaya/dokumen/'+self.ident+'/ubah',('/biaya',[('/biaya','Biaya'),('/biaya/dokumen/'+self.ident,'Detail'),('','Ubah')])),
            ('/biaya-dibayar-di-muka',('/biaya-dibayar-di-muka',[('','Biaya Dibayar di Muka')])),
            ('/jurnal-umum/berulang',('/jurnal-umum/berulang',[('','Transaksi Berulang')])),
            ('/penjualan/barang/'+self.ident+'/ubah',('/penjualan/barang',[('/penjualan/barang','Faktur Barang'),('/penjualan/barang/'+self.ident,'Detail'),('','Ubah')]))):
            self.assertEqual(h.route(path),expected)


class RequestIsolation(unittest.IsolatedAsyncioTestCase):
    async def test_post_endpoint_referer_never_becomes_get_parent_on_second_invalid(self):
        ident=str(uuid4()); observed=[]
        async def endpoint(scope,receive,send): observed.append(h.logical_path())
        app=h.HeaderRequestContext(endpoint)
        routes=[SimpleNamespace(methods={'GET'},path_regex=re.compile('/jurnal-manual/baru')),SimpleNamespace(methods={'GET'},path_regex=re.compile('/jurnal-manual/'+ident+'/ubah'))]
        for action,expected in [('buat','/jurnal-manual/baru'),('ubah','/jurnal-manual/'+ident+'/ubah')]:
            path='/jurnal-manual/'+ident+'/'+action
            scope=dict(type='http',app=SimpleNamespace(routes=routes),path=path,method='POST',headers=[(b'host',b'local.invalid'),(b'referer',('https://local.invalid'+path).encode())])
            await app(scope,None,None)
            self.assertEqual(observed[-1],expected)

    async def test_stock_double_validation_does_not_use_literal_simpan_as_uuid(self):
        from fastapi import FastAPI
        from uuid import UUID
        app=FastAPI()
        paths=['/penjualan/barang','/manufaktur/konversi','/pembelian/tagihan']
        async def detail(ident:UUID): return {}
        async def new(): return {}
        for base in paths:
            app.add_api_route(base+'/baru',new,methods=['GET'])
            app.add_api_route(base+'/{ident}',detail,methods=['GET'])
            app.add_api_route(base,new,methods=['GET'])
        observed=[]
        async def endpoint(scope,receive,send): observed.append(h.logical_path())
        middleware=h.HeaderRequestContext(endpoint)
        ident=str(uuid4())
        cases=[('/penjualan/barang/simpan/'+ident,'/penjualan/barang/baru'),('/manufaktur/konversi/simpan/'+ident,'/manufaktur/konversi/baru'),('/pembelian/tagihan/simpan/baru/'+ident,'/pembelian/tagihan/baru'),('/pembelian/tagihan/simpan/ubah/'+ident,'/pembelian/tagihan')]
        for path,expected in cases:
            scope=dict(type='http',app=app,path=path,method='POST',headers=[(b'host',b'local.invalid'),(b'referer',('https://local.invalid'+path).encode())])
            await middleware(scope,None,None)
            self.assertEqual(observed[-1],expected)


    async def test_asset_post_preview_and_second_validation_keep_get_form_back_without_referer(self):
        ident,proof=str(uuid4()),str(uuid4())
        cases=[
            ('/pembelian-aset/'+ident+'/aksi/dp','/pembelian-aset/'+ident+'/form/dp','/pembelian-aset/'+ident),
            ('/aset-tetap/'+ident+'/simpan/catat_tiba','/aset-tetap/'+ident+'/form/catat_tiba','/aset-tetap/'+ident),
            ('/penawaran-aset/'+ident+'/aksi/terima','/penawaran-aset/'+ident+'/form/terima','/penawaran-aset/'+ident),
            ('/pembelian-aset/'+ident+'/bukti/'+proof+'/aksi/terima','/pembelian-aset/'+ident+'/bukti/'+proof+'/form/terima','/pembelian-aset/'+ident+'/bukti/'+proof),
            ('/pembelian-aset/'+ident+'/bukti/'+proof+'/aksi/catat','/pembelian-aset/'+ident+'/bukti/baru','/pembelian-aset/'+ident+'/bukti'),
            ('/aset-tetap/'+ident+'/simpan/tambah','/aset-tetap/baru','/aset-tetap'),
        ]
        routes=[SimpleNamespace(methods={'GET'},path_regex=re.compile(re.escape(form)))for path,form,parent in cases]
        observed=[]
        async def endpoint(scope,receive,send):observed.append((h.logical_path(),h.page_header('Periksa')))
        middleware=h.HeaderRequestContext(endpoint)
        for path,form,parent in cases:
            for ref in ('','https://local.invalid'+path,'https://evil.invalid'+form):
                with self.subTest(path=path,referer=ref):
                    headers=[(b'host',b'local.invalid')]
                    if ref:headers.append((b'referer',ref.encode()))
                    await middleware(dict(type='http',app=SimpleNamespace(routes=routes),path=path,method='POST',headers=headers),None,None)
                    logical,html=observed[-1]
                    self.assertEqual(logical,form)
                    self.assertIn('data-nav-back href="'+parent+'"',html)
                    self.assertNotRegex(html,r'id="page-back"[^>]* hidden')
                    self.assertEqual(h._request.get(),('','GET',''))

    async def test_asset_post_fallback_never_invents_unregistered_get_or_accepts_invalid_identity(self):
        ident=str(uuid4());observed=[]
        routes=[SimpleNamespace(methods={'GET'},path_regex=re.compile('/pembelian-aset'))]
        async def endpoint(scope,receive,send):observed.append(h.logical_path())
        middleware=h.HeaderRequestContext(endpoint)
        for path in('/pembelian-aset/'+ident+'/aksi/unknown','/pembelian-aset/not-a-uuid/aksi/dp'):
            await middleware(dict(type='http',app=SimpleNamespace(routes=routes),path=path,method='POST',headers=[(b'host',b'local.invalid')]),None,None)
            self.assertEqual(observed[-1],'/pembelian-aset')

    async def test_concurrent_thread_context_and_reset(self):
        seen=[]
        async def endpoint(scope,receive,send):
            await asyncio.sleep(0)
            seen.append(await asyncio.to_thread(h._request.get))
        app=h.HeaderRequestContext(endpoint)
        async def one(path,ref):
            routes=[SimpleNamespace(methods={'GET'},path_regex=re.compile('/biaya/dokumen/baru')), SimpleNamespace(methods={'GET'},path_regex=re.compile('/produk/baru'))]
            await app(dict(type='http',app=SimpleNamespace(routes=routes),path=path,method='POST',headers=[(b'host',b'local.invalid'),(b'referer',ref.encode())]),None,None)
        await asyncio.gather(one('/biaya','https://local.invalid/biaya/dokumen/baru'),one('/produk','https://evil.invalid/produk/baru'))
        self.assertEqual(set(seen),{('/biaya','POST','/biaya/dokumen/baru'),('/produk','POST','')})
        self.assertEqual(h._request.get(),('','GET',''))

if __name__=='__main__':unittest.main()

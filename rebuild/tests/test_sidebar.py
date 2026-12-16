"""Shared shell contracts; no database/network/business posting."""
from contextlib import nullcontext
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import os,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import web
from app import sidebar
SESSION=('actor','company','csrf')
FLAGS=('LAJUR_POSTING_ENABLED','LAJUR_KONTAK_ENABLED','LAJUR_PRODUK_ENABLED','LAJUR_PERSEDIAAN_ENABLED','LAJUR_PAJAK_ENABLED','LAJUR_FAKTUR_JASA_ENABLED')


class Identity:
    def __init__(self,company='Perusahaan QA',eligible=2):self.company=company;self.eligible=eligible;self.calls=[]
    def execute(self,query,args):self.calls.append((query,args));return self
    def fetchone(self):return (self.company,'qa@example.invalid',self.eligible)


def page(content='BODY_MARKER',company='Perusahaan QA',eligible=2,enabled=True):
    conn=Identity(company,eligible)
    with patch.dict(os.environ,{name:'1' if enabled else '0' for name in FLAGS}),patch.object(web.db,'identitas',return_value=nullcontext(conn)):
        response=web._page('Halaman QA',content,SESSION)
    return response,conn


class Structure(HTMLParser):
    def __init__(self):super().__init__();self.ids={};self.nav_depth=0;self.links=[];self.buttons=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if 'id' in attrs:self.ids[attrs['id']]=self.ids.get(attrs['id'],0)+1
        if tag=='nav' and (self.nav_depth or attrs.get('id')=='main-navigation'):self.nav_depth+=1
        if tag=='a' and self.nav_depth:self.links.append(attrs['href'])
        if tag=='button':self.buttons.append(attrs)
    def handle_endtag(self,tag):
        if tag=='nav' and self.nav_depth:self.nav_depth-=1


class ShellContract(unittest.TestCase):
    def test_one_navigation_preserves_existing_menu_and_permissions(self):
        response,conn=page();body=response.body.decode();tree=Structure();tree.feed(body)
        self.assertEqual(tree.links,['/draf','/penjualan','/biaya','/akun','/buku-besar','/kas-bank','/kontak','/produk','/pembelian','/persediaan','/pajak','/laporan'])
        self.assertTrue(all(tree.ids.get(name)==1 for name in ('sidebar-host','main-navigation','navigation-dialog','drawer-navigation','menu-toggle','menu-close','main-content')))
        self.assertEqual(len(conn.calls),1);self.assertTrue(all(q.lstrip().startswith('SELECT') for q,_ in conn.calls))
        self.assertEqual(response.headers['cache-control'],'no-store')

    def test_disabled_modules_are_not_exposed_in_mobile_copy(self):
        response,_=page(enabled=False);tree=Structure();tree.feed(response.body.decode())
        self.assertEqual(tree.links,['/draf'])
        self.assertEqual(tree.ids['main-navigation'],1)
        self.assertIn('Daftar Akun · belum aktif',response.body.decode())

    def test_menu_has_button_semantics_and_does_not_submit_an_operator_form(self):
        response,_=page();tree=Structure();tree.feed(response.body.decode())
        toggle=next(b for b in tree.buttons if b['id']=='menu-toggle');close=next(b for b in tree.buttons if b['id']=='menu-close')
        self.assertEqual(toggle['type'],'button');self.assertEqual(close['type'],'button')
        self.assertEqual(toggle['aria-controls'],'navigation-dialog');self.assertEqual(toggle['aria-haspopup'],'dialog');self.assertEqual(toggle['aria-expanded'],'false')
        self.assertIn('aria-labelledby="navigation-title"',response.body.decode())

    def test_company_and_content_escape_are_preserved(self):
        response,_=page(company='<script>bad()</script>',eligible=1)
        body=response.body.decode();self.assertNotIn('<script>bad()',body);self.assertIn('&lt;script&gt;bad()',body)
        self.assertNotIn('class="switch"',body)

    def test_navigation_initializes_in_stream_prefix_before_heavy_content(self):
        response,_=page('LAJUR_PRIVATE_STREAM_CONTENT_7fb92');body=response.body.decode();prefix=body.split('LAJUR_PRIVATE_STREAM_CONTENT_7fb92')[0]
        self.assertIn(sidebar.NAVIGATION_SCRIPT,prefix)
        self.assertLess(prefix.index('id="menu-toggle"'),prefix.index(sidebar.NAVIGATION_SCRIPT))
        self.assertLess(prefix.index(sidebar.NAVIGATION_SCRIPT),prefix.index('<main id="main-content"'))


class StreamMenuContract(unittest.IsolatedAsyncioTestCase):
    async def test_first_chunk_contains_working_menu_before_loader(self):
        calls=[];identity=Identity();request=SimpleNamespace(url=SimpleNamespace(path='/draf',query=''))
        with patch.dict(os.environ,{name:'1' for name in FLAGS}),patch.object(web.db,'identitas',return_value=nullcontext(identity)),patch.object(web,'_session',return_value=SESSION),patch.object(web,'_principal',return_value=nullcontext()),patch.object(web.identity_stream116,'stream_reads',side_effect=nullcontext):
            response=web._stream_page('QA',SESSION,request,lambda:calls.append('data') or '<p>Data</p>')
            first=await anext(response.body_iterator)
            self.assertEqual(calls,[]);self.assertIn('id="menu-toggle"',first);self.assertIn(sidebar.NAVIGATION_SCRIPT,first)
            second=await anext(response.body_iterator);self.assertEqual(calls,['data']);self.assertIn('<p>Data</p>',second)


if __name__=='__main__':unittest.main()

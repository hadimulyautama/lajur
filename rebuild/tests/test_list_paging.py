"""Server pagination contract: request isolation, streaming, counts and filters."""
import asyncio
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
import sys,unittest
from urllib.parse import parse_qs,urlsplit
from unittest.mock import patch
from uuid import uuid4
import httpx
from starlette.applications import Starlette
from starlette.responses import JSONResponse,StreamingResponse
from starlette.routing import Route
from starlette.concurrency import iterate_in_threadpool
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import list_paging as p,jurnal_umum as journal,jurnal_umum_tampilan as view,produk_web

class Elements(HTMLParser):
    def __init__(self,text):super().__init__();self.tags=[];self.feed(text)
    def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))

class Contract(unittest.TestCase):
    def setUp(self):self.token=p._current.set(p.Preferences(20,'/produk',(('q','Gabah & PK'),('status','arsip'),('page','4'),('per_page','20'))))
    def tearDown(self):p._current.reset(self.token)
    def test_real_server_window_and_sentinel_not_rendered(self):
        records=[dict(id=uuid4(),akar_id=uuid4(),nomor='JU-'+str(i),referensi='',tanggal=date(2026,12,4),baris=[dict(debit=1,kredit=0)],aksi='buat',jenis='manual') for i in range(21)]
        html=view.listing(records,4,general=True)
        rows=[attrs for tag,attrs in Elements(html).tags if tag=='tr'and'data-transaction-row'in attrs]
        self.assertEqual(len(rows),20)
        self.assertEqual(len({row['data-row-key']for row in rows}),20)
        self.assertNotIn('>JU-20<',html)
        self.assertIn('Baris 61–80',html)
        self.assertEqual(p.offset(4),60)
        self.assertIn('LIMIT 21 OFFSET %s',p.sql(journal.GENERAL_SQL))
        self.assertIn('ORDER BY diposting_pada DESC,id DESC',p.sql(journal.GENERAL_SQL))
    def test_filters_retained_and_size_change_starts_at_one(self):
        tags=Elements(p.controls('/produk',4,True,count=21)).tags
        fields=[a for t,a in tags if t=='input'];self.assertIn({'type':'hidden','name':'page','value':'1'},fields)
        self.assertEqual([a['value'] for t,a in tags if t=='option'],['10','20','50','100'])
        for t,a in tags:
            if t=='a':
                q=parse_qs(urlsplit(a['href']).query);self.assertEqual(q['q'],['Gabah & PK']);self.assertEqual(q['status'],['arsip']);self.assertEqual(q['per_page'],['20']);self.assertIn(q['page'][0],['3','5'])
        self.assertNotIn('method="post"',p.controls('/produk',4,True))
    def test_empty_loading_last_page_and_escaping(self):
        for more,loading in [(False,False),(True,True)]:
            html=p.controls('/produk',1,more,{'q':'<script>'},count=0,loading=loading)
            self.assertNotIn('<script>',html);self.assertIn('value="100"',html)
            self.assertNotIn('class="page-link"',html)
        self.assertNotIn('page=10001',p.controls('/jurnal-umum',10000,True))
        self.assertNotIn('page=100001',p.controls('/produk',100000,True))
    def test_lookups_are_not_list_pagination(self):
        html=produk_web.navigate('/persediaan/barang/baru',1,True,{'q':'gabah'})
        self.assertNotIn('name="per_page"',html);self.assertIn('page=2',html)
    def test_foreign_sql_rejected(self):
        for sql in ('SELECT 1','DELETE FROM x LIMIT 50','SELECT 1 LIMIT 51 OFFSET %s; SELECT 2 LIMIT 51 OFFSET %s'):
            with self.assertRaises(ValueError):p.sql(sql)

class RequestIsolation(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        async def endpoint(request):
            size=p.size();await asyncio.sleep(0)
            return JSONResponse(dict(size=p.size(),same=size==p.size(),offset=p.offset(int(request.query_params.get('page','1')))))
        async def stream(request):
            def generate():
                yield str(p.size())+'|'
                yield str(p.offset(2))
            return StreamingResponse(iterate_in_threadpool(generate()))
        self.app=p.ListPreferences(Starlette(routes=[Route('/produk',endpoint),Route('/stream',stream),Route('/jurnal-umum',endpoint)]))
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url='https://fixture.invalid')
    async def asyncTearDown(self):await self.client.aclose()
    async def test_concurrent_requests_and_threaded_streams_stay_scoped(self):
        sizes=[10,20,50,100]*4
        result=await asyncio.gather(*(self.client.get('/stream?per_page='+str(n)) for n in sizes))
        self.assertEqual([r.text for r in result],[str(n)+'|'+str(n) for n in sizes])
        self.assertEqual(p.size(),20)
        responses=await asyncio.gather(*(self.client.get('/produk?per_page='+str(n)+'&page=2') for n in sizes))
        self.assertEqual([r.json()['offset'] for r in responses],sizes)
    async def test_cookie_and_invalid_parameters_before_stream(self):
        r=await self.client.get('/produk?per_page=20');self.assertEqual(r.json()['size'],20)
        self.assertIn('HttpOnly',r.headers['set-cookie']);self.assertEqual((await self.client.get('/produk')).json()['size'],20)
        for query in ('per_page=0','per_page=15','per_page=200','per_page=20&per_page=50','page=0','versi_page=-1','page=1&page=2','page=100001'):
            r=await self.client.get('/stream?'+query);self.assertEqual(r.status_code,422,query)
        self.assertEqual((await self.client.get('/jurnal-umum?page=10001')).status_code,422)
    async def test_fresh_default20_preserves_saved_size_and_explicit_override(self):
        self.assertEqual((await self.client.get('/produk')).json()['size'],20)
        self.assertEqual((await self.client.get('/jurnal-umum')).json()['size'],20)
        saved=await self.client.get('/produk?page=2',headers={'Cookie':p.COOKIE+'=50'})
        self.assertEqual((saved.json()['size'],saved.json()['offset']),(50,50))
        explicit=await self.client.get('/produk?per_page=10&page=2',headers={'Cookie':p.COOKIE+'=50'})
        self.assertEqual((explicit.json()['size'],explicit.json()['offset']),(10,10))
        self.assertIn(p.COOKIE+'=10',explicit.headers['set-cookie'])

    async def test_all_sizes_offsets_and_no_silent_broadening(self):
        for n in (10,20,50,100):
            r=await self.client.get('/produk?per_page='+str(n)+'&page=3');self.assertEqual(r.json()['offset'],n*2)
        self.client.cookies.set(p.COOKIE,'bad')
        self.assertEqual((await self.client.get('/produk')).json()['size'],20)

if __name__=='__main__':unittest.main()

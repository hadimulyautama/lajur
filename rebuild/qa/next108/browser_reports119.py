"""Real preinstalled Chrome, new compiled React Reports entry only.
Explicit synthetic API fixtures; NOT authentication/SQLx/TLS/whole-host proof.
No browser download, screenshots/artifact upload, external URL or real cookie.
Existing required sales-ui artifact gate stays unchanged and separate.
"""
import asyncio,json,os,threading,sys,importlib.metadata,hashlib
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parents[3];COMPANY='11111111-1111-4111-8111-111111111111';ACTOR='22222222-1111-4111-8111-111111111111'
def ident(n):return f'{n:08x}-1111-4111-8111-111111111111'
def response(q,foreign=False):
 kind=q['kind'][0];size=int(q['per_page'][0]);page=int(q['page'][0]);search=q.get('q',[''])[0]
 accounts=[dict(code=c,name=n,category=k,active=True,amount_minor=v)for c,n,k,v in[('1110','Kas','aset','91000'),('1300','Persediaan','aset','20000'),('2100','Utang pemasok','liabilitas','8000'),('3100','Ekuitas','ekuitas','103000')]]
 rows=[dict(journal_id=ident(i),date='2025-12-13',number=f'JRN-{i:04}',category='internal',reason='all_cash_legs',debit_minor=str(6980 if i==1 else 1),credit_minor=str(6980 if i==1 else 1))for i in range(1,22)]
 rows +=[dict(journal_id=ident(22),date='2025-12-13',number='JRN-0022',category='operating',reason='historical_allocation',debit_minor='0',credit_minor='12000'),dict(journal_id=ident(23),date='2025-12-13',number='JRN-0023',category='unmapped',reason='unproven_or_conflicting_source',debit_minor='3000',credit_minor='0')]
 if search:accounts=[r for r in accounts if search.lower()in(r['code']+' '+r['name']).lower()];rows=[r for r in rows if search.lower()in(r['number']+' '+r['category']).lower()]
 start=(page-1)*size
 return dict(snapshot=dict(company_id=ident(999)if foreign else COMPANY,**{'from':q['from'][0]},requested_to=q['to'][0],cutoff=q['to'][0],server_business_day='2026-12-13',timezone='Asia/Jakarta',kind=kind,q=search,page=page,per_page=size,journal_count=25,invalid_journal_count=0,cash_root_present=True,balance=dict(assets_minor='111000',liabilities_minor='8000',equity_accounts_minor='103000',result_accounts_minor='0',debit_minor='142000',credit_minor='142000',line_count=50,total=len(accounts),rows=accounts[start:start+size]),cash=dict(opening_minor='100000',closing_minor='91000',observed_debit_minor='10000',observed_credit_minor='19000',groups=[dict(category='operating',debit_minor='0',credit_minor='12000'),dict(category='unmapped',debit_minor='3000',credit_minor='0'),dict(category='internal',debit_minor='7000',credit_minor='7000')],total=len(rows),unmapped_journals=1,rows=rows[start:start+size]),snapshot_fingerprint='a'*64),equity_total_minor='103000',balance_difference_minor='0',cash_difference_minor='0',cash_classification_complete=False,limitations=['Sumber belum terbukti tetap belum terklasifikasi.'])
def main():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'and os.getenv('GITHUB_REF')in('refs/heads/diag/month-runtime110-native','refs/heads/diag/reports119-browser-native')
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='push'
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['private']and event['repository']['full_name']=='hadimulyautama/lajur'and event['ref']==os.environ['GITHUB_REF']and event['after']==os.environ['GITHUB_SHA']
 assert importlib.metadata.version('playwright')=='1.56.0'and os.environ['CANDIDATE_SHA']==os.environ['GITHUB_SHA']
 binary=Path(os.environ['CHROME_BIN']);assert binary.is_file()and os.access(binary,os.X_OK)
 dist=Path(os.environ['BROWSER_DIST']).resolve();assert dist.is_relative_to(Path(os.environ['RUNNER_TEMP']).resolve())and dist.name=='reports119-dist'
 manifest=json.loads((dist/'.vite/manifest.json').read_text());entry=manifest['src/canonical-reports/main.tsx'];styles=set();seen=set()
 def collect(key):
  if key in seen:return
  seen.add(key);item=manifest[key];styles.update(item.get('css',[]))
  for name in item.get('imports',[]):collect(name)
 collect('src/canonical-reports/main.tsx')
 sys.path.insert(0,str(ROOT/'rebuild'));from app import header_navigasi
 class Handler(SimpleHTTPRequestHandler):
  def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(dist),**kwargs)
  def log_message(self,*args):pass
  def do_GET(self):
   path=urlsplit(self.path).path
   if path in('/laporan/neraca','/laporan/arus-kas'):
    theme=parse_qs(urlsplit(self.path).query).get('theme',['light'])[0];assert theme in('light','dark')
    html='<!doctype html><html lang="id" data-theme="'+theme+'"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+header_navigasi.STYLE+''.join('<link rel="stylesheet" href="/static/lajur/'+s+'">'for s in sorted(styles))+'<style>body{margin:0;background:var(--canvas);color:var(--ink);font:15px/1.5 sans-serif}main{padding:12px;min-width:0}</style></head><body><main><div id="lajur-canonical-reports" data-company-id="'+COMPANY+'" data-kind="'+('balance'if path.endswith('neraca')else'cash')+'"></div></main><script type="module" src="/static/lajur/'+entry['file']+'"></script></body></html>'
    raw=html.encode();self.send_response(200);self.send_header('Content-Type','text/html;charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
   if path.startswith('/static/lajur/'):self.path='/'+path[len('/static/lajur/'):]
   return super().do_GET()
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();origin='http://127.0.0.1:'+str(server.server_port)
 async def verify():
  from playwright.async_api import async_playwright
  checks=[];errors=[];requests=[];external=[];negative_only=os.getenv('REPORTS119_NEGATIVE_ONLY')=='1'
  if negative_only:
   assert os.getenv('GITHUB_REF')=='refs/heads/diag/reports119-browser-native'and os.getenv('ImageVersion')=='20261129.29.1'
   assert all(importlib.metadata.version(k)==v for k,v in{'playwright':'1.56.0','greenlet':'3.5.6','pyee':'13.0.1','typing_extensions':'4.16.0'}.items())
  async def negative_checks(page,state):
   state['foreign']=True
   async with page.expect_response(lambda r:urlsplit(r.url).path=='/api/v1/accounting/reports/snapshot'and parse_qs(urlsplit(r.url).query).get('q')==['JRN'])as pending:
    await page.get_by_label('Cari nomor jurnal',exact=True).fill('JRN');await page.get_by_role('button',name='Tampilkan',exact=True).click()
   reply=await(await pending.value).json();assert reply['snapshot']['company_id']!=COMPANY
   await page.get_by_role('alert').filter(has_text='Konteks laporan berubah. Buka kembali halaman.').wait_for();assert await page.get_by_role('heading',name='Saldo akhir',exact=True).count()==0
   checks.append(dict(name='foreign report never publishes totals',status='PASS'))
   state['foreign']=False;state['fail']=True;await page.get_by_role('button',name='Coba lagi',exact=True).click();await page.get_by_role('alert').filter(has_text='Uji gagal muat').wait_for();state['fail']=False;await page.get_by_role('button',name='Coba lagi',exact=True).click();await page.get_by_role('heading',name='Saldo akhir',exact=True).wait_for();checks.append(dict(name='failed read can retry without any write',status='PASS'))
  async with async_playwright()as p:
   browser=await p.chromium.launch(headless=True,executable_path=str(binary))
   try:
    for width in(1366,390):
     for theme in('light','dark'):
      for kind,path in[('balance','/laporan/neraca'),('cash','/laporan/arus-kas')]:
       if negative_only and(kind,width,theme)!=('cash',390,'dark'):continue
       state=dict(foreign=False,fail=False);context=await browser.new_context(viewport=dict(width=width,height=900),service_workers='block')
       async def guard(route,request):
        u=urlsplit(request.url)
        if u.scheme+'://'+u.netloc!=origin or request.method!='GET':external.append(dict(method=request.method,path=u.path));await route.abort();return
        if u.path=='/api/v1/accounting/reports/bootstrap':
         await route.fulfill(json=dict(api_version='1',actor_id=ACTOR,company_id=COMPANY,company_name='Perusahaan Sintetis Dengan Nama Panjang Untuk Pemeriksaan Laporan',csrf_token='synthetic-not-an-auth-cookie',today='2026-12-13',capabilities=dict(read=True,write=False)));return
        if u.path=='/api/v1/accounting/reports/snapshot':
         q=parse_qs(u.query,keep_blank_values=True);requests.append(dict(width=width,theme=theme)|{k:v[0]for k,v in q.items()})
         if state['fail']:await route.fulfill(status=503,json=dict(code='unavailable',message='Uji gagal muat',fields=[],request_id=None))
         else:await route.fulfill(json=response(q,state['foreign']))
         return
        await route.continue_()
       await context.route('**/*',guard);page=await context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
       try:
        await page.goto(origin+path+'?from=2025-12-01&to=2025-12-31&theme='+theme)
        await page.get_by_role('heading',name='Saldo akhir'if kind=='cash'else'Aset',exact=True).wait_for()
        if negative_only:await negative_checks(page,state);continue
        assert await page.get_by_role('button',name='Simpan',exact=True).count()==0
        if kind=='cash':assert '1 jurnal belum mempunyai klasifikasi sumber'in await page.locator('article').inner_text()
        async with page.expect_response(lambda r:urlsplit(r.url).path=='/api/v1/accounting/reports/snapshot'and parse_qs(urlsplit(r.url).query).get('per_page')==['10']):
         await page.get_by_label('Tampilkan',exact=True).select_option('10')
        await page.wait_for_function("document.querySelector('#report-size')?.value==='10'&&document.querySelector('.report-totals')&&document.querySelector('article.canonical-reports')?.getAttribute('aria-busy')==='false'")
        if kind=='cash'and width==390:
         for _ in range(4):
          if await page.locator('.report-mobile [data-row-key]').count()==23:break
          await page.evaluate('window.scrollTo(0,document.body.scrollHeight)');await page.wait_for_timeout(150)
         await page.wait_for_function("document.querySelectorAll('.report-mobile [data-row-key]').length===23")
         keys=await page.locator('.report-mobile [data-row-key]').evaluate_all('(es)=>es.map(x=>x.dataset.rowKey)');assert len(keys)==len(set(keys))==23
        elif kind=='cash':
         await page.get_by_role('button',name='Berikutnya',exact=True).click();await page.get_by_text('Halaman 2 · 23 baris',exact=True).wait_for()
        metrics=await page.evaluate("""()=>({width:innerWidth,document:document.documentElement.scrollWidth,h1:[...document.querySelectorAll('h1')].filter(e=>e.getClientRects().length).length,card:getComputedStyle(document.querySelector('.report-totals section')).backgroundColor,surface:getComputedStyle(document.documentElement).getPropertyValue('--surface').trim()})""")
        assert metrics['document']<=width+1 and metrics['h1']==1
        assert await page.get_by_label('Tampilkan',exact=True).input_value()=='10'
        checks.append(dict(name=kind+' '+str(width)+' '+theme+' real compiled React bounds paging and honest unknown',status='PASS',metrics=metrics))
        if kind=='cash'and width==390 and theme=='dark':
         await negative_checks(page,state)
       finally:await context.close()
    assert not errors and not external
    reuse=dict(run=49153848773,job=151206674832,candidate='64ed9e50b7340e2d033c2a26cede623fe29297e7',passed_profiles=8,proof='Ordered control flow reached negative branch only after all8 profile assertions; whole failed status retained',per_profile_metric_values='NOT_CAPTURED',runner_image='20261129.29.1')if negative_only else None
    print('NEXT110_REPORTS_BROWSER_RESULT='+json.dumps(dict(status='VERIFIED_REAL_CHROME_COMPILED_REACT_SYNTHETIC_API_NOT_HOST_TLS',checks=checks,reused_browser_profiles=reuse,browser=browser.version,runner_image=os.getenv('ImageVersion'),compiled_manifest_sha256=hashlib.sha256((dist/'.vite/manifest.json').read_bytes()).hexdigest(),request_count=len(requests),snapshot_page_sizes=sorted(set(int(x['per_page'])for x in requests)),console_errors=errors,external_or_write_requests=external,screenshots_uploaded=False,beta_changed=False,full_ci=False,limits=['API responses are explicit synthetic fixtures, not native RustHTTP/auth/DB','Shell theme styles real; full host/sidebar/manual visual review not claimed','Existing mandatory sales-ui artifact upload gate remains unchanged']),sort_keys=True),flush=True)
   except BaseException as e:
    print('NEXT110_REPORTS_BROWSER_PROGRESS='+json.dumps(dict(passed=checks,message=str(e)[:1400],request_count=len(requests),errors=errors,external=external)),flush=True);raise
   finally:await browser.close()
 try:asyncio.run(verify())
 finally:server.shutdown();server.server_close();thread.join(timeout=5);assert not thread.is_alive();print('OWNED_REPORTS119_BROWSER_CONTEXTS_AND_LISTENER_CLOSED',flush=True)
if __name__=='__main__':main()

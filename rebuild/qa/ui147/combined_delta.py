"""Exact combined UI delta on the existing private Actions runner; synthetic GETs only."""
import asyncio,contextlib,hashlib,json,os,platform,shutil,subprocess,sys,threading,uuid
from datetime import date
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from uuid import UUID
from unittest.mock import patch
BASE='ac34b96153e8168e0cb57c0c4d8d7ed950608db5'
NODE='docker.io/library/node@sha256:43aeff40f4afc22e83f7589a2f37e111cff5ca84529571f1c8415bcc5fcc21b2'
ROOT=Path(__file__).resolve().parents[3]
TEMP=Path(os.environ['RUNNER_TEMP']).resolve()
OUT=TEMP/'ui147-evidence';BUILD=OUT/'compiled-ui';DIST=BUILD/'dist'
assert platform.system()=='Linux'and os.getenv('GITHUB_ACTIONS')=='true'
assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
assert OUT.parent==TEMP and not OUT.exists()and not OUT.is_symlink()
allowed=set(["rebuild/app/web.py","rebuild/app/header_navigasi.py","rebuild/app/frontend_assets.py","rebuild/app/main.py","rebuild/app/settings_web.py","frontend/vite.config.ts","frontend/src/components/SettingsEmpty.tsx","frontend/src/settings/main.tsx","docs/qa/settings145/REVIEW.md","rebuild/tests/test_settings145.py","frontend/src/dashboard/App.tsx","frontend/src/dashboard/main.tsx","frontend/src/dashboard/model.ts","frontend/src/dashboard/dashboard.css","frontend/src/dashboard/App.test.tsx","frontend/src/dashboard/model.test.ts","frontend/src/dashboard/main.test.tsx","frontend/src/dashboard/fixtures.ts","rebuild/app/dashboard_web.py","docs/qa/dashboard146/REVIEW.md","rebuild/tests/test_dashboard146.py","rebuild/app/jurnal_umum_tampilan.py","rebuild/tests/test_jurnal_umum.py","rebuild/qa/journal143/browser_delta.py",".github/workflows/journal143-visual.yml","docs/qa/journal143/REVIEW.md","docs/qa/dashboard146/NAVIGATION-REVIEW147.md","rebuild/qa/ui147/combined_delta.py","docs/qa/dashboard146/COMBINED-GATE147.md","rebuild/tests/test_sidebar.py"])
changed=set(subprocess.check_output(['git','diff','--name-only',BASE,'HEAD'],cwd=ROOT,text=True).splitlines())
assert changed<=allowed,sorted(changed-allowed)
assert subprocess.check_output(['git','hash-object','rebuild/app/web.py'],cwd=ROOT,text=True).strip()=='ca35a59282eba8d979e0ec0a88296d3f53259bba'
assert subprocess.check_output(['git','hash-object','rebuild/app/header_navigasi.py'],cwd=ROOT,text=True).strip()=='c1055ce592f90692c52f53b00a3ff63912a4166d'
OUT.mkdir(mode=0o700);BUILD.mkdir()
producer='lajur-ui147-'+uuid.uuid4().hex
shell="""set -eu
mkdir -p /tmp/frontend
cp /source/package.json /source/package-lock.json /source/index.html /source/tsconfig.json /source/vite.config.ts /tmp/frontend/
cp -R /source/src /tmp/frontend/src
cd /tmp/frontend
node -e 'if(Number(process.versions.node.split(".")[0])!==22)process.exit(1)'
npm ci --ignore-scripts
node node_modules/vitest/vitest.mjs run src/dashboard/App.test.tsx --maxWorkers=1 --reporter=json --outputFile=/result/dashboard-component.json
npm run build
cp -R dist /result/dist
"""
command=['docker','run','--rm','--name',producer,'--user',str(os.getuid())+':'+str(os.getgid()),'--read-only','--tmpfs','/tmp:rw,exec,nosuid,size=2147483648','--env','HOME=/tmp','--mount','type=bind,src='+str(ROOT/'frontend')+',dst=/source,readonly','--mount','type=bind,src='+str(BUILD)+',dst=/result',NODE,'sh','-c',shell]
try:
 result=subprocess.run(command,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=190)
 (BUILD/'build.log').write_text(result.stdout)
 assert result.returncode==0,'Pinned build/component delta failed; see build.log'
finally:subprocess.run(['docker','rm','-f',producer],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
assert DIST.is_dir()and not DIST.is_symlink()
assert all(p.stat().st_uid==os.getuid()for p in DIST.rglob('*')),'Producer ownership mismatch'
assets={}
for p in (DIST/'assets').iterdir():
 if p.is_file()and not p.is_symlink()and p.suffix in('.js','.css'):assets['/static/lajur/assets/'+p.name]=p
component=json.loads((BUILD/'dashboard-component.json').read_text())
assert component['numTotalTests']==6 and component['numPassedTests']==6
manifest=json.loads((DIST/'.vite/manifest.json').read_text())
for entry in('src/dashboard/main.tsx','src/settings/main.tsx','src/report-catalog/main.tsx'):assert entry in manifest
metadata=dict(image=NODE,source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),frontend_lock_sha256=hashlib.sha256((ROOT/'frontend/package-lock.json').read_bytes()).hexdigest(),assets={k:hashlib.sha256(v.read_bytes()).hexdigest()for k,v in assets.items()},producer_uid=os.getuid())
sys.path.insert(0,str(ROOT/'rebuild'))
from fastapi.testclient import TestClient
from app.main import app
from app import web,db,header_navigasi as header,frontend_assets,report_catalog_web as catalog,jurnal_umum_tampilan as view
ACTOR=UUID('11111111-1111-4111-8111-111111111111');COMPANY=UUID('22222222-2222-4222-8222-222222222222')
SESSION=(ACTOR,COMPANY,'ui147-synthetic')
ROW=dict(id=UUID(int=101),akar_id=UUID(int=201),tanggal=date(2026,12,17),nomor='JU-UI147',referensi='Referensi sintetis',aksi='buat',baris=[dict(akun='1100',debit=10000,kredit=0),dict(akun='3000',debit=0,kredit=10000)],nomor_jurnal='JU-UI147',nomor_versi='')
ITEMS=[dict(id=i,title=t,category=c,description=d,href=h)for i,t,c,d,h,f in catalog.DESCRIPTORS if i in('jurnal-umum','arus-kas','kas-bank','piutang','utang')]
class Identity:
 def execute(self,sql,args):
  assert sql.startswith('SELECT c.nama,u.email'),'Unexpected identity query'
  return self
 def fetchone(self):return('Perusahaan Uji Sintetis','qa@example.invalid',1)
def blocked(*a,**k):raise AssertionError('Real database forbidden')
client=None;seen=[];errors=[]
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_POST(self):self.send_error(405)
 def do_GET(self):
  path=urlsplit(self.path).path;seen.append(path)
  if path in assets:
   raw=assets[path].read_bytes();mime='text/javascript'if path.endswith('.js')else'text/css'
  else:
   try:
    if path=='/jurnal-umum':
     with header.page_context(path):r=web._page('Jurnal Umum',view.listing([ROW],1,general=True),SESSION)
    elif path=='/jurnal/'+str(ROW['id']):
     with header.page_context(path):r=web._page('Detail Jurnal',view.legacy_detail(dict(ROW,jurnal_id=ROW['id']),csrf='',company=COMPANY,posting_enabled=False),SESSION)
    elif path=='/__qa__/source-disabled':
     with patch.object(catalog,'reports',return_value=[]):r=client.get('/beranda')
    else:r=client.get(self.path)
    raw=r.content if hasattr(r,'content')else r.body
    if r.status_code!=200:self.send_response(r.status_code);self.end_headers();self.wfile.write(raw);return
    mime='text/html; charset=utf-8'
   except Exception as exc:
    errors.append(type(exc).__name__);self.send_error(500,type(exc).__name__);return
  self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
def snapshot(query,zero=False):
 q=parse_qs(query,keep_blank_values=True);opening='0'if zero else'12500';closing='0'if zero else'17500'
 return dict(snapshot=dict(company_id=str(COMPANY),kind='cash',**{'from':q['from'][0]},requested_to=q['to'][0],cutoff=q['to'][0],server_business_day=q['to'][0],timezone='Asia/Jakarta',q=q['q'][0],page=int(q['page'][0]),per_page=int(q['per_page'][0]),invalid_journal_count=0,cash_root_present=True,snapshot_fingerprint='a'*64,cash=dict(opening_minor=opening,closing_minor=closing,total=123,rows=[dict(debit_minor='1',credit_minor='0')])),balance_difference_minor='0',cash_difference_minor='0',cash_classification_complete=False)
async def verify(origin):
 from playwright.async_api import async_playwright
 checks=[];blocked_requests=[]
 async with async_playwright()as pw:
  browser=await pw.chromium.launch(headless=True,executable_path=os.environ['CHROME_BIN'])
  try:
   for width in(1366,768,360,390):
    for theme in('light','dark'):
     context=await browser.new_context(viewport=dict(width=width,height=900),service_workers='block')
     await context.add_init_script('localStorage.setItem("lajur.theme.v1",'+json.dumps(theme)+')')
     release=asyncio.Event();api_calls=[];mode='ready'
     async def route_request(route,request):
      u=urlsplit(request.url)
      if u.scheme+'://'+u.netloc!=origin or request.method!='GET':
       blocked_requests.append(request.method+' '+u.path);await route.abort();return
      if u.path=='/api/v1/accounting/reports/bootstrap':
       api_calls.append(u.path);await release.wait()
       if mode=='denied':await route.fulfill(status=403,json=dict(code='forbidden',message='Akses sintetis dicabut.',fields=[]));return
       await route.fulfill(status=200,json=dict(api_version='1',actor_id=str(ACTOR),company_id=str(COMPANY),company_name='Perusahaan Uji Sintetis',csrf_token='synthetic',today='2026-12-17',capabilities=dict(read=True,write=False)));return
      if u.path=='/api/v1/accounting/reports/snapshot':
       api_calls.append(u.path)
       if mode=='error':await route.fulfill(status=503,json=dict(code='unavailable',message='Galat sintetis.',fields=[]));return
       await route.fulfill(status=200,json=snapshot(u.query,mode=='zero'));return
      await route.continue_()
     await context.route('**/*',route_request)
     page=await context.new_page();page.set_default_timeout(6000);page.on('pageerror',lambda e:errors.append(str(e)))
     async def no_overflow():
      assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
      assert await page.locator('h1').count()==1
     async def menu_link(path):
      toggle=page.locator('#menu-toggle')
      if await toggle.is_visible():
       await toggle.click();await page.locator('#navigation-dialog[open]').wait_for()
       link=page.locator('#drawer-navigation a[href="'+path+'"]')
      else:link=page.locator('#main-navigation a[href="'+path+'"]')
      await link.focus();await page.keyboard.press('Enter');await page.wait_for_url(origin+path)
     try:
      r=await page.goto(origin+'/beranda');assert r.status==200
      await page.locator('.lajur-dashboard').wait_for()
      assert await page.locator('#main-navigation a[href="/beranda"]').count()==1
      assert await page.locator('#main-navigation a[href="/pengaturan"]').count()==1
      status=page.locator('.dashboard-balance [role="status"]')
      assert await status.evaluate('(e)=>e.getBoundingClientRect().width<=1&&e.getBoundingClientRect().height<=1')
      assert not await page.locator('.dashboard-cutoff').count()
      await no_overflow()
      checks.append(dict(width=width,theme=theme,case='loading-accessible-no-visible-block',status='PASS'))
      release.set();await page.get_by_text('Rp175,00',exact=True).first.wait_for()
      assert len(api_calls)==2,api_calls
      assert await page.locator('.dashboard-invoices .dashboard-missing').all_text_contents()==['Belum tersedia','Belum tersedia']
      await no_overflow()
      if width<=600:
       assert await page.locator('.dashboard-priorities').evaluate('(e)=>e.getBoundingClientRect().top')<await page.locator('.dashboard-invoices').evaluate('(e)=>e.getBoundingClientRect().top')
      await page.screenshot(path=str(OUT/(str(width)+'-'+theme+'-dashboard.png')),full_page=True)
      checks.append(dict(width=width,theme=theme,case='full-snapshot-two-existing-GETs-invoice-unavailable',status='PASS'))
      mode='error';await page.get_by_role('button',name='Muat ulang saldo',exact=True).click()
      await page.get_by_text('Saldo belum dapat dimuat atau diverifikasi. Coba lagi, atau buka Kas & Bank bila tersedia.',exact=True).wait_for()
      assert not await page.get_by_text('Rp175,00',exact=True).count();assert len(api_calls)==4
      mode='zero';await page.get_by_role('button',name='Muat ulang saldo',exact=True).click()
      await page.get_by_text('Rp0,00',exact=True).first.wait_for();assert len(api_calls)==6
      mode='denied';await page.get_by_role('button',name='Muat ulang saldo',exact=True).click()
      await page.get_by_text('Saldo belum dapat dimuat atau diverifikasi. Coba lagi, atau buka Kas & Bank bila tersedia.',exact=True).wait_for()
      assert len(api_calls)==7 and not await page.get_by_text('Rp0,00',exact=True).count()
      checks.append(dict(width=width,theme=theme,case='error-retry-real-zero-revoked-clears-values',status='PASS'))
      await menu_link('/pengaturan');await page.locator('#settings-empty>section').wait_for()
      assert await page.get_by_text('Belum ada pengaturan yang tersedia.',exact=True).count()==1
      assert not await page.locator('#main-content form,#main-content input,#main-content button').count()
      await no_overflow();await page.screenshot(path=str(OUT/(str(width)+'-'+theme+'-settings.png')),full_page=True)
      await menu_link('/laporan');await page.locator('#report-catalog .report-catalog').wait_for()
      await page.locator('#main-content a[href="/jurnal-umum"]').click();await page.wait_for_url(origin+'/jurnal-umum')
      assert not await page.locator('#main-navigation a[href="/jurnal-umum"]').count()
      assert await page.locator('#main-navigation a[href="/jurnal-manual"]').count()==1
      target='/jurnal/'+str(ROW['id'])
      link=page.locator('#main-content a[href="'+target+'"]:visible').first
      await link.focus();await page.keyboard.press('Enter');await page.wait_for_url(origin+target)
      back=page.locator('#page-back');await back.focus();await page.keyboard.press('Enter');await page.wait_for_url('**/jurnal-umum*')
      await no_overflow()
      checks.append(dict(width=width,theme=theme,case='actual-menu-settings-catalog-journal-detail-back',status='PASS'))
      before=len(api_calls);await page.goto(origin+'/__qa__/source-disabled')
      await page.get_by_text('Ringkasan saldo belum tersedia untuk akses atau fitur saat ini.',exact=True).wait_for()
      assert len(api_calls)==before
      assert not await page.get_by_text('Rp0,00',exact=True).count()
      await no_overflow()
      checks.append(dict(width=width,theme=theme,case='disabled-source-no-GET-no-fabricated-zero',status='PASS'))
     except BaseException:
      release.set();await page.screenshot(path=str(OUT/(str(width)+'-'+theme+'-failure.png')),full_page=True)
      (OUT/'partial.json').write_text(json.dumps(dict(checks=checks,api_calls=api_calls,errors=errors)))
      raise
     finally:release.set();await context.close()
   assert not errors and not blocked_requests
   return dict(status='PASS_COMBINED_UI147',checks=checks,build=metadata,component_tests=6,requests=seen,errors=errors,blocked_requests=blocked_requests,limits=['Synthetic identity and API DTOs, not PostgreSQL authentication/RBAC or financial posting proof','Two existing GETs observed in each initial browser load; not live API latency or capacity benchmark','Reuses unchanged Journal empty/error/print/pagination and Dashboard model31/entry6 results'])
  finally:await browser.close()
server=None;thread=None;result=None
try:
 with contextlib.ExitStack()as stack:
  stack.enter_context(patch.dict(os.environ,dict(LAJUR_PUBLIC_HOST='ui147-fixture.up.railway.app',LAJUR_CSRF_SECRET='ui147-synthetic-secret-with-32-characters',LAJUR_POSTING_ENABLED='1',LAJUR_JURNAL_MANUAL_ENABLED='1',LAJUR_FRONTEND_DIST=str(DIST))))
  stack.enter_context(patch.object(web,'_session',return_value=SESSION))
  stack.enter_context(patch.object(db,'identitas',return_value=contextlib.nullcontext(Identity())))
  stack.enter_context(patch.object(db,'perusahaan',side_effect=blocked))
  stack.enter_context(patch.object(catalog,'reports',return_value=ITEMS))
  client=stack.enter_context(TestClient(app,base_url='https://ui147-fixture.up.railway.app'))
  frontend_assets.artifact.cache_clear()
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  result=asyncio.run(verify('http://127.0.0.1:'+str(server.server_port)))
finally:
 if server is not None:server.shutdown();server.server_close()
 if thread is not None:thread.join(timeout=5);assert not thread.is_alive()
 frontend_assets.artifact.cache_clear()
 assert DIST.parent==BUILD and BUILD.parent==OUT and OUT.parent==TEMP and not DIST.is_symlink()
 if DIST.exists():shutil.rmtree(DIST)
 assert not DIST.exists()
 (OUT/'runtime-cleanup.json').write_text(json.dumps(dict(server_closed=True,compiled_dist_removed=not DIST.exists(),containers_ephemeral=True)))
if result:
 result['runtime_cleanup']='PASS';(OUT/'result.json').write_text(json.dumps(result,indent=2));print('UI147_RESULT='+json.dumps(result),flush=True)

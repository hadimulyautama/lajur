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
subprocess.run(['git','diff','--exit-code','1cea7760831655d0cbb5aaf341faafdad8a45f8d','HEAD','--','frontend',':(exclude)frontend/src/dashboard/dashboard.css'],cwd=ROOT,check=True)
subprocess.run(['git','diff','--exit-code','2a4c3adb3407a8021d0ee89ce6d91fb42799f9e0','HEAD','--','rebuild/app'],cwd=ROOT,check=True)
for evidence_commit in('1cea7760831655d0cbb5aaf341faafdad8a45f8d','2a4c3adb3407a8021d0ee89ce6d91fb42799f9e0'):
 subprocess.run(['git','cat-file','-e',evidence_commit+'^{commit}'],cwd=ROOT,check=True)
 subprocess.run(['git','merge-base','--is-ancestor',evidence_commit,'HEAD'],cwd=ROOT,check=True)
OUT.mkdir(mode=0o700);BUILD.mkdir()
producer='lajur-ui147-'+uuid.uuid4().hex
shell="""set -eu
mkdir -p /tmp/frontend
cp /source/package.json /source/package-lock.json /source/index.html /source/tsconfig.json /source/vite.config.ts /tmp/frontend/
cp -R /source/src /tmp/frontend/src
cd /tmp/frontend
node -e 'if(Number(process.versions.node.split(".")[0])!==22)process.exit(1)'
npm ci --ignore-scripts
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
     calls=[]
     async def route_request(route,request):
      u=urlsplit(request.url)
      if u.scheme+'://'+u.netloc!=origin or request.method!='GET':
       blocked_requests.append(request.method+' '+u.path);await route.abort();return
      if u.path=='/api/v1/accounting/reports/bootstrap':
       calls.append(u.path);await route.fulfill(status=200,json=dict(api_version='1',actor_id=str(ACTOR),company_id=str(COMPANY),company_name='Perusahaan Uji Sintetis',csrf_token='synthetic',today='2026-12-17',capabilities=dict(read=True,write=False)));return
      if u.path=='/api/v1/accounting/reports/snapshot':
       calls.append(u.path);await route.fulfill(status=200,json=snapshot(u.query));return
      await route.continue_()
     await context.route('**/*',route_request)
     page=await context.new_page();page.set_default_timeout(6000);page.on('pageerror',lambda e:errors.append(str(e)))
     try:
      response=await page.goto(origin+'/beranda');assert response.status==200
      await page.get_by_text('Rp175,00',exact=True).first.wait_for()
      assert await page.evaluate('document.documentElement.dataset.theme')==theme
      assert await page.locator('#theme-toggle').get_attribute('aria-checked')==str(theme=='dark').lower()
      assert len(calls)==2
      selector='.dashboard-heading p:not(.dashboard-eyebrow),.dashboard-note,.dashboard-section-head>span,.dashboard-priority p,.dashboard-period,.dashboard-movement dt,.dashboard-invoice .dashboard-eyebrow,.dashboard-missing,.dashboard-marker'
      ratios=await page.locator(selector).evaluate_all("""es=>{
       const rgb=s=>{const n=s.match(/[0-9.]+/g)?.map(Number);if(!n||n.length<3)throw Error('Unparsed color '+s);return n};
       const lum=rgb=>rgb.slice(0,3).map(v=>v/255).map(v=>v<=0.04045?v/12.92:Math.pow((v+0.055)/1.055,2.4)).reduce((s,v,i)=>s+v*[0.2126,0.7152,0.0722][i],0);
       return es.map(e=>{let parent=e,bg;while(parent){const c=rgb(getComputedStyle(parent).backgroundColor);if(c.length<4||c[3]>=0.999){bg=c;break;}parent=parent.parentElement;}if(!bg)throw Error('No opaque background');const color=rgb(getComputedStyle(e).color),a=lum(color),b=lum(bg);return {class:e.className||e.tagName,foreground:color,background:bg,ratio:(Math.max(a,b)+0.05)/(Math.min(a,b)+0.05)}});
      }""")
      assert len(ratios)>=12
      assert min(x['ratio']for x in ratios)>=4.5,ratios
      assert await page.locator('h1').count()==1
      assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
      await page.screenshot(path=str(OUT/(str(width)+'-'+theme+'-palette.png')),full_page=True)
      checks.append(dict(width=width,theme=theme,case='theme-aware-notes-labels-and-unavailable-text',status='PASS',minimum_contrast=min(x['ratio']for x in ratios),measurements=ratios))
     except BaseException:
      await page.screenshot(path=str(OUT/(str(width)+'-'+theme+'-failure.png')),full_page=True)
      (OUT/'partial.json').write_text(json.dumps(dict(checks=checks,errors=errors)))
      raise
     finally:await context.close()
   assert not errors and not blocked_requests
   return dict(status='PASS_PALETTE_UI147_DELTA',checks=checks,build=metadata,component_tests_run=0,reused=dict(combined_source='1cea7760831655d0cbb5aaf341faafdad8a45f8d',combined_run=49984135285,content_and_layout_cases=40,component_cases=6,frontend_except_palette_identical_verified=True,toolbar_desktop_tablet_run=49985509245,toolbar_desktop_tablet_artifact=17085126843,toolbar_desktop_tablet_cases=8,toolbar_mobile_run=49986012473,toolbar_mobile_artifact=17084808702,toolbar_mobile_cases=8,application_identical_verified=True),errors=errors,blocked_requests=blocked_requests,limits=['Synthetic identity and GET DTOs, not financial/authentication proof','Palette contrast only newly tested; content/layout/toolbar behavior reused under exact source binding','Computed text contrast on flat surfaces; no claim of exhaustive accessibility or service latency'])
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

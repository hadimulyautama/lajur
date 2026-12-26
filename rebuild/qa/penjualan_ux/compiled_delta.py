"""UI125 delta: compiled React + actual presentation components, synthetic GET DTOs only.
Runs inside the existing authorized Actions sales-ui job. No hosted requests,
database, file:// preview, backend copies, workflow or permission changes.
"""
import asyncio,hashlib,json,os,pathlib,platform,subprocess,threading,uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,unquote
from render_fixtures import ACTOR,COMPANY
NODE='docker.io/library/node@sha256:43aeff40f4afc22e83f7589a2f37e111cff5ca84529571f1c8415bcc5fcc21b2'
def need(ok,message):
 if not ok:raise AssertionError(message)
def build_frontend(repo,out):
 need(platform.system()=='Linux'and os.environ.get('GITHUB_ACTIONS')=='true','Authorized Linux Actions runner required')
 need(os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur','Wrong repository')
 need(out.parent==pathlib.Path(os.environ['RUNNER_TEMP']).resolve()and out.name=='lajur-sales-ui-evidence','Wrong evidence directory')
 root=out/'compiled-ui';root.mkdir()
 name='lajur-ui125-'+uuid.uuid4().hex
 # Exactly the standalone frontend build inputs; no env/auth/DB/workspace copy.
 script='''set -eu
mkdir -p /build/frontend
cp /source/package.json /source/package-lock.json /source/index.html /source/tsconfig.json /source/vite.config.ts /build/frontend/
cp -R /source/src /build/frontend/src
cd /build/frontend
node --version
node -e 'if(Number(process.versions.node.split(".")[0])!==22)process.exit(1)'
npm --version
npm ci --ignore-scripts
npm run build
cp -R dist /result/dist
'''
 command=['docker','run','--rm','--name',name,'--mount','type=bind,src='+str(repo/'frontend')+',dst=/source,readonly','--mount','type=bind,src='+str(root)+',dst=/result',NODE,'sh','-c',script]
 try:
  result=subprocess.run(command,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=160)
  (root/'build.log').write_text(result.stdout)
  need(result.returncode==0,'Pinned frontend build failed; see compiled-ui/build.log')
 finally:
  subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
 dist=root/'dist';manifest=json.loads((dist/'.vite/manifest.json').read_text())
 entry=manifest['src/canonical-reports/main.tsx'];styles=set();seen=set()
 def collect(key):
  if key in seen:return
  seen.add(key);row=manifest[key];styles.update(row.get('css',[]))
  for child in row.get('imports',[]):collect(child)
 collect('src/canonical-reports/main.tsx')
 assets={}
 for f in(dist/'assets').iterdir():
  if f.is_file()and not f.is_symlink()and f.suffix in('.js','.css'):assets['/static/lajur/assets/'+f.name]=f
 markup=''.join('<link rel="stylesheet"href="/static/lajur/'+s+'">'for s in sorted(styles))+'<script type="module"src="/static/lajur/'+entry['file']+'"></script>'
 metadata=dict(image=NODE,source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),workflow_event_sha=os.environ['GITHUB_SHA'],frontend_lock_sha256=hashlib.sha256((repo/'frontend/package-lock.json').read_bytes()).hexdigest(),assets={k:hashlib.sha256(v.read_bytes()).hexdigest()for k,v in assets.items()})
 return root,assets,markup,metadata
async def verify(repo,out):
 repo=pathlib.Path(repo).resolve();out=pathlib.Path(out).resolve()
 root,assets,markup,metadata=build_frontend(repo,out)
 from app import header_navigasi as header,pembelian_aset65_ui as asset
 def document(body):return ('<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport"content="width=device-width,initial-scale=1">'+header.STYLE+markup+'</head><body><main id="main-content">'+body+'</main></body></html>').encode()
 pages={}
 for kind,path in [('balance','/laporan/neraca'),('cash','/laporan/arus-kas')]:
  pages[path]=document('<div id="lajur-canonical-reports"data-company-id="'+str(COMPANY)+'"data-kind="'+kind+'"></div>')
 with header.page_context('/pembelian/aset'):
  pages['/__qa__/asset-tabs']=document(asset.STYLE+header.page_header('Pembelian Aset')+'<div class="purchase-workflow">'+asset.nav('penawaran')+'</div>')
 seen=[]
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def do_POST(self):self.send_error(405)
  def do_GET(self):
   path=unquote(urlsplit(self.path).path);seen.append(path)
   if path in pages:raw=pages[path];mime='text/html; charset=utf-8'
   elif path in assets:raw=assets[path].read_bytes();mime='text/javascript'if path.endswith('.js')else'text/css'
   elif path=='/laporan':raw=b'<!doctype html><html><body><h1>Laporan sintetis</h1></body></html>';mime='text/html'
   else:self.send_error(404);return
   self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 origin='http://127.0.0.1:'+str(server.server_port);checks=[];errors=[];blocked=[]
 from playwright.async_api import async_playwright
 try:
  async with async_playwright()as pw:
   browser=await pw.chromium.launch(headless=True,executable_path=os.environ['CHROME_BIN'])
   try:
    for width in(1366,360,390):
     for theme in('light','dark'):
      for kind,path,label in[('balance','/laporan/neraca','Neraca'),('cash','/laporan/arus-kas','Arus Kas')]:
       context=await browser.new_context(viewport=dict(width=width,height=900),service_workers='block')
       release=asyncio.Event();mode='success'
       async def guard(route,request):
        u=urlsplit(request.url)
        if u.scheme+'://'+u.netloc!=origin or request.method!='GET':blocked.append(request.method+' '+u.path);await route.abort();return
        if u.path=='/api/v1/accounting/reports/bootstrap':
         await release.wait()
         await route.fulfill(status=200,json=dict(actor_id=str(ACTOR),company_id=str(COMPANY),company_name='Perusahaan Sintetis',today='2026-12-16',csrf_token='synthetic-unused',role='admin'));return
        if u.path=='/api/v1/accounting/reports/snapshot':
         if mode=='error':await route.fulfill(status=503,json=dict(code='unavailable',message='Galat sintetis; coba lagi.',fields=[],request_id=None));return
         from urllib.parse import parse_qs
         q=parse_qs(u.query,keep_blank_values=True)
         await route.fulfill(status=200,json=dict(snapshot=dict(company_id=str(COMPANY),kind=kind,**{'from':q['from'][0]},requested_to=q['to'][0],cutoff=q['to'][0],q=q['q'][0],page=int(q['page'][0]),per_page=int(q['per_page'][0]),snapshot_fingerprint='synthetic',balance=dict(total=0,rows=[],assets_minor='0',liabilities_minor='0',equity_accounts_minor='0',result_accounts_minor='0'),cash=dict(total=0,rows=[],opening_minor='0',closing_minor='0',groups=[],unmapped_journals=0)),equity_total_minor='0',balance_difference_minor='0',cash_difference_minor='0',cash_classification_complete=True,limitations=['Fixture UI kosong, bukan bukti akuntansi.']));return
        await route.continue_()
       await context.route('**/*',guard)
       page=await context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
       try:
        await page.goto(origin+path,wait_until='domcontentloaded')
        await page.locator('.report-location h1').wait_for(state='attached')
        need(await page.locator('.report-location h1').text_content()==label,'Compiled React route title absent')
        back=page.get_by_role('link',name='Kembali ke Laporan',exact=True)
        need(await back.is_visible()and await back.get_attribute('href')=='/laporan','Loading lost real Back')
        await page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
        need(await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),'Loading overflow')
        checks.append(dict(width=width,theme=theme,kind=kind,state='compiled-loading',status='PASS'))
        # Actual scoped return memory, initialized only after the actor/company bootstrap.
        target='/laporan?q=kas&kategori=Keuangan&company='+str(COMPANY)
        await page.evaluate('([key,url])=>sessionStorage.setItem(key,JSON.stringify({at:Date.now(),url}))',['lajur.report-catalog.v1:'+str(ACTOR)+':'+str(COMPANY),target])
        release.set()
        await page.locator('.canonical-reports .report-filters').wait_for(state='visible')
        await page.get_by_role('status').filter(has_text='Tidak ada').first.wait_for(state='visible')
        need(await back.get_attribute('href')==target,'Compiled report lost scoped filtered return')
        need(await page.locator('h1').count()==1,'Duplicate route headings')
        need(await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),'Ready overflow')
        await back.focus();need(await back.evaluate('(e)=>e===document.activeElement'),'Keyboard cannot focus real Back')
        await page.screenshot(path=str(root/(str(width)+'-'+theme+'-'+kind+'-ready.png')),full_page=True)
        checks.append(dict(width=width,theme=theme,kind=kind,state='compiled-ready-filtered-back',status='PASS'))
        mode='error';await page.get_by_role('button',name='Tampilkan',exact=True).click()
        # Change the filter to ensure a real request rather than a cached same-key render.
        await page.locator('#report-search').fill('sintetis');await page.get_by_role('button',name='Tampilkan',exact=True).click()
        await page.get_by_role('alert').filter(has_text='Galat sintetis').wait_for(state='visible')
        need(await back.is_visible(),'Error lost real Back')
        need(await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),'Error overflow')
        await page.screenshot(path=str(root/(str(width)+'-'+theme+'-'+kind+'-error.png')),full_page=True)
        await back.focus();await page.keyboard.press('Enter');await page.wait_for_url(origin+target)
        checks.append(dict(width=width,theme=theme,kind=kind,state='compiled-error-keyboard-return',status='PASS'))
       finally:release.set();await context.close()
      context=await browser.new_context(viewport=dict(width=width,height=900),service_workers='block')
      try:
       page=await context.new_page();await page.goto(origin+'/__qa__/asset-tabs');await page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
       tabs=page.locator('.purchase-tabs a');need(await tabs.count()==len(asset.domain.STAGES),'Missing asset stages')
       for n,(key,label)in enumerate(asset.domain.STAGES):
        link=tabs.nth(n);need(await link.text_content()==label,'Changed stage label')
        need(await link.get_attribute('href')==asset.domain.BASE+'?tab='+key,'Changed stage destination')
        await link.focus();need(await link.evaluate('(e)=>e===document.activeElement'),'Asset stage not keyboard focusable')
        need((await link.bounding_box())['height']>=44,'Small stage tap target')
       need(await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),'Asset tabs overflow')
       await page.screenshot(path=str(root/(str(width)+'-'+theme+'-asset-tabs.png')),full_page=True)
       checks.append(dict(width=width,theme=theme,state='actual-asset-tabs',status='PASS'))
      finally:await context.close()
    from page_titles213 import verify as verify_page_titles
    await verify_page_titles(browser,root,origin,pages,checks,errors,blocked,header)
    from purchasing_entry222 import verify as verify_purchasing_entry222
    await verify_purchasing_entry222(browser,root,origin,pages,checks,errors,blocked)
   finally:await browser.close()
 finally:server.shutdown();server.server_close();thread.join(timeout=5)
 need(not errors and not blocked,'Browser errors or unapproved requests')
 result=dict(status='PASS_COMPILED_UI_DELTA',checks=checks,build=metadata,requests=seen,errors=errors,blocked=blocked,limits=['Synthetic GET DTOs and actual presentation components only','No authentication, PostgreSQL, financial, hosted or physical-iPhone proof','No copied backend source or prior denied file previews'])
 (root/'REPORT.json').write_text(json.dumps(result,indent=2));print('UI125_COMPILED='+json.dumps(dict(status=result['status'],checks=len(checks),build=metadata)),flush=True)
 return result

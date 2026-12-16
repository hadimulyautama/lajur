"""Compiled React catalogue delta only; official isolated Actions localhost fixture."""
import argparse,asyncio,hashlib,json,mimetypes,os,platform,sys,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote,urlsplit
from uuid import UUID

async def verify(dist,out):
 assert platform.system()=='Linux' and os.environ.get('GITHUB_ACTIONS')=='true'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'
 root=Path(os.environ['RUNNER_TEMP']).resolve()
 assert dist.parent==root and dist.name=='report117-dist' and not dist.is_symlink()
 assert out.parent==root and out.name=='report117-browser-evidence' and not out.exists()
 out.mkdir(mode=0o700)
 os.environ['LAJUR_FRONTEND_DIST']=str(dist)
 sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
 from app import report_catalog_web as catalogue,frontend_assets
 items=[dict(id=i,title=t,category=c,description=d,href=h)for i,t,c,d,h,f in catalogue.DESCRIPTORS if i in('neraca','arus-kas')]
 assert len(items)==2
 body=catalogue.content((UUID(int=1),UUID(int=2)),items,'','Semua')
 # Remove native fallback links deliberately. A check that passes must see the
 # real compiled React mount, not the already-correct initial server HTML.
 start=body.index('<div id="report-catalog">');stop=body.index('<script id="report-catalog-config"')
 body=body[:start]+'<div id="report-catalog"><p id="initial-only">Synthetic initial fallback</p></div>'+body[stop:]
 assert '<a 'not in body and all(x['href']in body for x in items)
 html=('<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport"content="width=device-width,initial-scale=1"></head><body>'+body+'</body></html>').encode()
 artifact=frontend_assets.artifact('src/report-catalog/main.tsx')
 assert artifact is not None
 asset_paths=artifact[2];requests=[]
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def do_POST(self):self.send_error(405)
  def do_GET(self):
   path=unquote(urlsplit(self.path).path);requests.append(path)
   if path=='/laporan':raw=html;kind='text/html; charset=utf-8'
   elif path.startswith(frontend_assets.PREFIX)and path[len(frontend_assets.PREFIX):]in asset_paths:
    target=asset_paths[path[len(frontend_assets.PREFIX):]]
    assert target.is_relative_to(dist)and target.is_file()
    raw=target.read_bytes();kind=frontend_assets.SAFE_SUFFIXES[target.suffix]
   else:self.send_error(404);return
   self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 from playwright.async_api import async_playwright
 origin='http://127.0.0.1:'+str(server.server_port);checks=[];errors=[];blocked=[]
 try:
  async with async_playwright()as p:
   browser=await p.chromium.launch(headless=True,executable_path=os.environ['CHROME_BIN'])
   try:
    for width in (1366,390):
     for theme in ('light','dark'):
      context=await browser.new_context(viewport=dict(width=width,height=900),service_workers='block')
      async def guard(route,request):
       url=urlsplit(request.url)
       if url.scheme+'://'+url.netloc!=origin or request.method!='GET':blocked.append(request.method+' '+url.path);await route.abort()
       else:await route.continue_()
      await context.route('**/*',guard)
      try:
       page=await context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
       response=await page.goto(origin+'/laporan');assert response.status==200
       await page.evaluate('(theme)=>document.documentElement.dataset.theme=theme',theme)
       await page.locator('#report-catalog .report-catalog').wait_for(state='visible')
       assert await page.locator('#initial-only').count()==0
       for row in items:
        card=page.locator('#report-catalog a[data-report-id="'+row['id']+'"]')
        assert await card.count()==1 and await card.is_visible()
        assert await card.get_attribute('href')==row['href']
        await card.focus();assert await card.evaluate('(a)=>a===document.activeElement')
       assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
       await page.screenshot(path=str(out/(str(width)+'-'+theme+'.png')),full_page=True)
       checks.append(dict(width=width,theme=theme,status='PASS_COMPILED_REACT_MOUNT',cards=[x['id']for x in items],native_anchors=0,react_cards=2))
      finally:await context.close()
   finally:await browser.close()
 finally:server.shutdown();server.server_close();thread.join(timeout=5);assert not thread.is_alive()
 assert not errors and not blocked
 result=dict(status='VERIFIED_COMPILED_CATALOGUE_REACT',commit=os.environ['GITHUB_SHA'],checks=checks,browser_errors=errors,blocked=blocked,
  entry=artifact[0],assets={name:hashlib.sha256(path.read_bytes()).hexdigest()for name,path in asset_paths.items()},requests=requests,
  limits=['Synthetic catalogue DTO from production descriptors; no operational data or DB','Initial fallback anchors removed to prove React mount','Not hosted/authentication/financial-reader evidence'],full_ci=False)
 (out/'result.json').write_text(json.dumps(result,indent=2))
 print('REPORT117_REACT_RESULT='+json.dumps(result,sort_keys=True),flush=True)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--dist',required=True);parser.add_argument('--out',required=True);args=parser.parse_args()
 asyncio.run(verify(Path(args.dist).resolve(),Path(args.out).resolve()))

"""Owned Chromium + built bundles + synthetic HTTP stubs; not PG/hosted proof."""
from pathlib import Path
import json,hashlib
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
R=Path(__file__).resolve().parents[2];Q=R/'docs/qa/shared_recovery92';OUT=Q/'BROWSER.json';assert not OUT.exists(),'Reconcile prior receipt first'
M=json.loads((R/'frontend/dist/.vite/manifest.json').read_text());origin='http://fixture-recovery.test'
id=lambda n:f'30000000-0000-4000-8000-{n:012}'
session=dict(api_version='1',actor_id=id(1),company_id=id(2),company_name='Perusahaan Contoh',csrf_token='c'*48,today='2026-12-10',capabilities=dict(read=True,write=True))
rep=dict(status='RUNNING_SYNTHETIC_BUILT_BROWSER',cases=[],full_ci=False,hosted=False,financial_post_count=0,limitations=['Chromium only; no Safari/WebKit','Built frontend with synthetic HTTP stub; not PostgreSQL or Beta session'])
def save():OUT.write_text(json.dumps(rep,indent=2,ensure_ascii=False)+'\n')
save()
with sync_playwright()as pw:
 browser=pw.chromium.launch(headless=True)
 try:
  for area in ['receiving','purchasing']:
   path='/pembelian/penerimaan'if area=='receiving'else'/pembelian/penyelesaian';api='/api/v1/purchasing/'+('receiving'if area=='receiving'else'settlements');entry='index.html'if area=='receiving'else'src/purchasing/main.tsx';asset=M[entry]
   styles=set(asset.get('css',[]))
   def deps(key):
    for i in M[key].get('imports',[]):styles.update(M[i].get('css',[]));deps(i)
   deps(entry)
   html='<html lang="id"><head><meta name="viewport" content="width=device-width,initial-scale=1">'+''.join('<link rel="stylesheet" href="/static/lajur/'+x+'">'for x in styles)+'</head><body><main id="main-content" tabindex="-1"><div id="lajur-'+area+'"></div></main><script type="module" src="/static/lajur/'+asset['file']+'"></script></body></html>'
   for width in [1366,390]:
    for corrupt in [True,False]:
     c=dict(area=area,width=width,corrupt=corrupt,calls=[],errors=[]);rep['cases'].append(c);save()
     context=browser.new_context(viewport=dict(width=width,height=844),locale='id-ID',service_workers='block')
     try:
      key='lajur-'+area+'-pending:'+session['actor_id']+':'+session['company_id'];value={'request_id':id(3),'event_id':id(4)};value.update({'receipt_id':id(5)}if area=='receiving'else{'document_id':id(5),'kind':'invoice'})
      context.add_init_script('sessionStorage.setItem('+json.dumps(key)+','+json.dumps('{'if corrupt else json.dumps(value))+');')
      def route(rt):
       u=urlsplit(rt.request.url);p=u.path;c['calls'].append(dict(method=rt.request.method,path=p));assert u.scheme+'://'+u.netloc==origin,'No external requests allowed';assert rt.request.method=='GET','No POST allowed'
       if p.startswith('/static/lajur/'):
        f=R/'frontend/dist'/p.removeprefix('/static/lajur/');assert f.is_file()and f.resolve().is_relative_to((R/'frontend/dist').resolve());rt.fulfill(status=200,body=f.read_bytes(),content_type='application/javascript'if f.suffix=='.js'else'text/css');return
       if p==api+'/bootstrap':rt.fulfill(json=session);return
       if p==api+'/requests/'+id(3):rt.fulfill(json=dict(receipt_id=id(99),document_id=id(99),event_id=id(99),revision=1,number='QA',replayed=True));return
       if p==path or p.startswith(path+'/'):rt.fulfill(body=html,content_type='text/html');return
       raise AssertionError('Unexpected fixture request '+p)
      context.route('**/*',route);page=context.new_page();page.on('pageerror',lambda e:c['errors'].append(str(e)));page.goto(origin+path)
      title='Hasil Simpan belum dapat dipastikan'if corrupt else'Periksa hasil Simpan';expect(page.get_by_role('heading',name=title,exact=True)).to_be_visible()
      if corrupt:expect(page.get_by_role('button',name='Periksa status',exact=True)).to_have_count(0)
      else:
       button=page.get_by_role('button',name='Periksa status',exact=True);button.focus();page.keyboard.press('Enter');expect(page.get_by_text('Status tidak cocok'+('. Jangan membuat ulang transaksi.'if area=='receiving'else'; jangan membuat ulang transaksi.'),exact=True)).to_be_visible();expect(button).to_be_enabled()
      c['geometry']=page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');assert c['geometry']['scroll']<=width+1
      f=Q/(area+'-'+str(width)+'-'+str(corrupt)+'.png');page.screenshot(path=str(f),full_page=True);c['screenshot_sha256']=hashlib.sha256(f.read_bytes()).hexdigest();assert not c['errors'];assert not any(x['method']!='GET'for x in c['calls']);c['status']='PASS';save()
     finally:context.close()
 finally:browser.close()
rep.update(status='PASS_8_BUILT_CHROMIUM_CASES_1366_390',all_owned_browser_resources_closed=True);save();print(rep['status'])

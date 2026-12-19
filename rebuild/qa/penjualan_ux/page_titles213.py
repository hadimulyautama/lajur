"""UI213: actual compiled page titles, synthetic GET responses, existing runner only."""
import asyncio,json
from urllib.parse import urlsplit,parse_qs

async def verify(browser,root,origin,pages,checks,errors,blocked,header):
 manifest=json.loads((root/'dist/.vite/manifest.json').read_text())
 actor='22222222-2222-4222-8222-222222222222'
 company='33333333-3333-4333-8333-333333333333'
 document='44444444-4444-4444-8444-444444444444'
 session=dict(api_version='1',actor_id=actor,company_id=company,company_name='Perusahaan QA',csrf_token='synthetic-unused',today='2026-12-19',capabilities=dict(read=True,write=False))
 specs=[
  dict(kind='returns',entry='src/sales-returns/main.tsx',path='/penjualan/retur',mount='lajur-sales-returns',api='/api/v1/sales/returns',label='Retur Penjualan',search='Cari nomor atau pelanggan'),
  dict(kind='conversion',entry='src/lot-conversion/main.tsx',path='/manufaktur/konversi',mount='lajur-lot-conversion',api='/api/v1/inventory/lot-conversions',label='Konversi Produk',search='Cari konversi'),
 ]
 def markup(entry):
  seen=set();css=set()
  def collect(key):
   if key in seen:return
   seen.add(key);row=manifest[key];css.update(row.get('css',[]))
   for child in row.get('imports',[]):collect(child)
  collect(entry)
  return ''.join('<link rel="stylesheet" href="/static/lajur/'+s+'">'for s in sorted(css))+'<script type="module" src="/static/lajur/'+manifest[entry]['file']+'"></script>'
 def need(ok,message):
  if not ok:raise AssertionError(message)
 async def clipped(page):
  facts=await page.locator('h1,.transaction-page-title,.lajur-page-title').evaluate_all("""els=>els.map(e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return {text:e.textContent,position:s.position,width:r.width,height:r.height,clip:s.clipPath}})""")
  need(bool(facts),'Page identity missing from accessible document')
  need(all(f['position']=='absolute' and f['width']<=1.1 and f['height']<=1.1 and f['clip']!='none' for f in facts),'Visible page title: '+json.dumps(facts))
  need(await page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),'Page-title delta overflow')
 for spec in specs:
  with header.page_context(spec['path']):shell=header.page_header(spec['label'])
  body=shell+'<div id="'+spec['mount']+'" data-company-id="'+company+'"></div>'
  pages[spec['path']]=('<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+header.STYLE+markup(spec['entry'])+'</head><body><main id="main-content">'+body+'</main></body></html>').encode()
  for width in(1366,360,390):
   for theme in('light','dark'):
    context=await browser.new_context(viewport=dict(width=width,height=900),service_workers='block')
    release=asyncio.Event();mode='ready'
    requests=[]
    async def guard(route,request):
     u=urlsplit(request.url)
     if u.scheme+'://'+u.netloc!=origin or request.method!='GET':
      blocked.append(request.method+' '+u.path);await route.abort();return
     if u.path.startswith(spec['api']):
      requests.append(u.path)
      if u.path==spec['api']+'/bootstrap':
       await release.wait();await route.fulfill(status=200,json=session);return
      if u.path==spec['api']+'/documents':
       if mode=='error':
        await route.fulfill(status=503,json=dict(code='unavailable',message='Galat QA judul halaman.',fields=[],request_id=None));return
       if spec['kind']=='returns':
        item=dict(document_id=document,date='2026-12-19',customer=dict(id=actor,label='Pelanggan QA'),number='RET-QA-1',total_minor='100',status='active',source_number='SJ-QA-1',origin='shipment')
       else:
        item=dict(document_id=document,date='2026-12-19',product=dict(id=actor,label='Produk QA'),number='KON-QA-1',warehouse=dict(id=company,label='Gudang QA'),quantity='1',unit='kg',status='active',detail_path=spec['path']+'/dokumen/'+document)
       q=parse_qs(u.query);await route.fulfill(status=200,json=dict(items=[item],pagination=dict(page=int(q.get('page',['1'])[0]),per_page=int(q.get('per_page',['20'])[0]),total=1,more=False)));return
      blocked.append('Unexpected API '+u.path);await route.abort();return
     await route.continue_()
    await context.route('**/*',guard)
    page=await context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    try:
     await page.goto(origin+spec['path'],wait_until='domcontentloaded')
     await page.evaluate('(theme)=>document.documentElement.dataset.theme=theme',theme)
     await page.locator('.lajur-page-title').first.wait_for(state='attached')
     await clipped(page)
     checks.append(dict(width=width,theme=theme,kind=spec['kind'],state='title-loading',status='PASS'))
     release.set()
     row=page.get_by_text('RET-QA-1'if spec['kind']=='returns'else'KON-QA-1',exact=True)
     await row.first.wait_for(state='visible')
     await clipped(page)
     field=page.get_by_label(spec['search'],exact=True);await field.focus()
     need(await field.evaluate('(e)=>e===document.activeElement'),'Search lost keyboard focus')
     need(await page.get_by_role('navigation',name='Breadcrumb').is_visible(),'Breadcrumb disappeared')
     await page.screenshot(path=str(root/(str(width)+'-'+theme+'-'+spec['kind']+'-title-ready.png')),full_page=True)
     checks.append(dict(width=width,theme=theme,kind=spec['kind'],state='title-ready-keyboard',status='PASS'))
     mode='error';await field.fill('gagal-qa');await field.press('Enter')
     await page.get_by_role('alert').filter(has_text='Galat QA judul halaman.').first.wait_for(state='visible')
     await clipped(page)
     need(await page.get_by_role('navigation',name='Breadcrumb').is_visible(),'Error lost breadcrumb')
     await page.screenshot(path=str(root/(str(width)+'-'+theme+'-'+spec['kind']+'-title-error.png')),full_page=True)
     checks.append(dict(width=width,theme=theme,kind=spec['kind'],state='title-error',status='PASS'))
    finally:
     release.set();await context.close()
 need(not errors and not blocked,'Title checks saw browser errors or unapproved requests')

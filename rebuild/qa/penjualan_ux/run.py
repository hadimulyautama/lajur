"""Portable presentation QA. Browser execution belongs on the authorized Linux runner."""
import argparse,asyncio,hashlib,importlib.metadata,json,os,pathlib,threading,traceback
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import parse_qs,urlsplit
from render_fixtures import generate,SID,DAY
def need(ok,msg):
 if not ok:raise AssertionError(msg)
async def browser_checks(manifest,out,origin,log):
 from playwright.async_api import async_playwright
 need(importlib.metadata.version('playwright')=='1.56.0','Use pinned playwright==1.56.0')
 checks=[];console=[];external=[];screens=out/'screenshots';screens.mkdir()
 async with async_playwright()as pw:
  options={'headless':True}
  if os.environ.get('CHROME_BIN'):options['executable_path']=os.environ['CHROME_BIN']
  browser=await pw.chromium.launch(**options)
  browser_version=browser.version
  try:
   for width in (1366,360,390):
    for theme in ('light','dark'):
     context=await browser.new_context(viewport=dict(width=width,height=900),service_workers='block')
     await context.add_init_script('localStorage.setItem("lajur.theme.v1",'+json.dumps(theme)+')')
     async def guarded(route,request):
      u=urlsplit(request.url)
      allowed=(u.scheme+'://'+u.netloc)==origin and(request.method=='GET'or(request.method=='POST'and u.path=='/penjualan/'+str(SID)+'/terima'))
      if not allowed:external.append(dict(method=request.method,path=u.path,host=u.netloc));await route.abort()
      else:await route.continue_()
     await context.route('**/*',guarded)
     page=await context.new_page();page.on('pageerror',lambda e:console.append(str(e)))
     try:
      for name,spec in manifest['cases'].items():
       response=await page.goto(origin+spec['path'])
       need(response.status==spec['status'],'Fixture HTTP status differs '+name)
       if name!='service-list-failed':await page.locator('#loading-state').wait_for(state='hidden')
       metrics=await page.evaluate("""()=>{const visible=e=>!!e.getClientRects().length;return{viewport:innerWidth,width:document.documentElement.scrollWidth,h1:[...document.querySelectorAll('h1')].filter(visible).map(e=>e.textContent),tabs:[...document.querySelectorAll('[role=tab],[role=tablist]')].filter(visible).length,brokenLabels:[...document.querySelectorAll('label[for]')].filter(visible).filter(e=>!e.control||!visible(e.control)).map(e=>e.htmlFor)}}""")
       need(metrics['width']<=width+1,'Document horizontal overflow '+name)
       need(len(metrics['h1'])==1 and not metrics['tabs']and not metrics['brokenLabels'],'Heading/navigation/label contract '+name)
       page_choices=await page.evaluate("""()=>{
        const extract=label=>{const nav=document.querySelector('#main-content nav[aria-label="'+label+'"]');if(!nav)return null;return[...nav.querySelectorAll(':scope > a,:scope > [aria-current="page"],li > a,li > [aria-current="page"]')].map(e=>({label:[...e.childNodes].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.textContent).join('').trim(),tag:e.tagName,href:e.getAttribute('href'),current:e.getAttribute('aria-current')==='page'}));};
        return{types:extract('Jenis Tagihan'),reports:extract('Laporan Penjualan')};
       }""")
       expected_type={'service-list':'Faktur Jasa','service-list-empty':'Faktur Jasa','service-list-failed':'Faktur Jasa','goods-list':'Faktur Barang','goods-detail':'Faktur Barang','goods-form':'Faktur Barang','service-deleted-list':None}
       if name in expected_type:
        need(page_choices['types']is not None,'Invoice-type navigation missing '+name)
       need(page_choices['reports']is None,'General report navigation must be centralized '+name)
       if name in ('receivables','report-catalog'):need(page_choices['types']is None,'Operational invoice tabs must not appear on a report '+name)
       if page_choices['types']is not None or page_choices['reports']is not None:
        metrics['sales_page_choices']=page_choices
        families=[('types',[('Faktur Jasa','/penjualan'),('Faktur Barang','/penjualan/barang')],expected_type.get(name))]
        for family,destinations,expected_current in families:
         choices=page_choices[family]
         need(choices is not None and len(choices)==len(destinations),'Incorrect semantic navigation grouping '+name+': '+family)
         for label,href in destinations:
          matches=[x for x in choices if x['label']==label]
          need(len(matches)==1,'Sales choice must remain present exactly once '+name+': '+label)
          choice=matches[0]
          if choice['current']:need(choice['tag']=='SPAN'and choice['href']is None,'Active sales destination must be a non-link label '+name)
          else:need(choice['tag']=='A'and choice['href']==href,'Inactive sales destination must link to its actual page '+name+': '+label)
          if name in expected_type:need(choice['current']==(label==expected_current),'Incorrect active sales destination '+name+': '+label)
       if name=='purchase-operational':
        nav=page.locator('#main-content [data-purchase-navigation]')
        need(await nav.count()==1,'Purchasing operational navigation missing')
        need(not await nav.locator('a[href="/pembelian/utang"]').count(),'Supplier report remains duplicated inside procurement')
        for stage,href,label in spec['expected_purchase_stages']:
         a=nav.locator('a[data-purchase-stage="'+stage+'"]')
         need(await a.count()==1 and await a.is_visible(),'Operational stage missing '+stage)
         need(await a.get_attribute('href')==href and(await a.inner_text()).strip()==label,'Operational destination changed '+stage)
         need((await a.get_attribute('aria-current')=='page')==(stage=='tagihan'),'Incorrect current stage')
         await a.focus();need(await a.evaluate('(e)=>e===document.activeElement'),'Stage keyboard focus lost')
         need((await a.bounding_box())['height']>=44,'Stage tap target below44px')
       if name=='supplier-debt-report':
        need(not await page.locator('#main-content [data-purchase-navigation]').count(),'Report still shows procurement navigation')
       if name=='report-purchase-filtered':
        need(await page.locator('#main-content a[href="/pembelian/utang"]').count()==1,'Laporan lost supplier debt destination')
        need(await page.locator('#main-content input[name=q]').input_value()=='utang','Catalogue filter value changed')
       if name=='service-list':
        th=await page.locator('#main-content th:visible').all_text_contents()
        need('Status pembukuan'in th,'Bookkeeping status label lost')
        need(await page.locator('#main-content nav[aria-label="Jenis Tagihan"] a[href="/penjualan/barang"]').count()==1,'Goods page navigation missing')
        need(await page.get_by_role('link',name='Tambah Faktur Jasa',exact=True).count()==1,'Jasa add CTA missing')
       if name.startswith('service-')and name in('service-unpaid','service-partial','service-historical'):
        body=await page.locator('#main-content').inner_text()
        expected={'service-unpaid':'Belum dibayar','service-partial':'Dibayar sebagian','service-historical':'Versi historis'}[name]
        need(expected in body,'Payment/historical status meaning lost')
        if name=='service-historical':need(not await page.locator('.sales-payment form').count(),'Historical version offers payment')
        else:
         details=page.locator('.sales-payment details')
         need(await details.get_attribute('open')is None,'Receipt form should initially be disclosed on demand')
         await details.locator('summary').click();need(await details.get_attribute('open')is not None,'Receipt disclosure failed')
       if name=='goods-detail':
        details=page.locator('details.sales-evidence')
        need(await details.count()==1,'Expected exactly one outer goods evidence disclosure')
        summary=details.locator(':scope > summary')
        need(await summary.count()==1 and(await summary.inner_text()).strip()=='Stok, HPP dan jurnal','Expected unique immediate outer evidence summary')
        need(await details.get_attribute('open')is None,'Goods technical evidence not collapsed initially')
        await summary.click();need(await details.get_attribute('open')is not None,'Outer goods evidence disclosure did not open')
        need('HPP'in await details.inner_text(),'Stock/HPP evidence lost')
       if name=='service-receipt-error':
        error=page.locator('.sales-payment [role=alert]')
        need(await page.locator('.sales-payment details').get_attribute('open')is not None,'Receipt error hidden in closed disclosure')
        need(await page.locator('.sales-payment [name=jumlah]').input_value()=='9999999.00','Error amount not retained')
        need(await page.locator('.sales-payment [name=rekening]').input_value()=='1100','Error bank not retained')
        need(await error.evaluate('(e)=>e===document.activeElement'),'Error did not receive focus')
       if name=='service-form':
        need('Tambah Faktur Jasa'in await page.locator('#main-content h2:visible').all_text_contents(),'New Jasa editor mode heading missing')
        crumb=page.locator('#page-breadcrumb [aria-current="page"]')
        need(await crumb.count()==1 and(await crumb.text_content()).strip()=='Tambah','Ready create editor breadcrumb did not identify Tambah')
        date_input=page.locator('.sales-editor[data-sales-ready="1"] input[name=tanggal][type=date]')
        need(await date_input.count()==1,'Expected one ready native date input')
        original_iso=await date_input.input_value()
        from datetime import date,timedelta
        chosen=date.fromisoformat(original_iso)
        caption=date_input.locator('xpath=following-sibling::*[1]')
        need(await caption.get_attribute('class')=='sales-date-caption','Native date caption is not immediate sibling')
        caption_id=await caption.get_attribute('id')
        need(caption_id in(await date_input.get_attribute('aria-describedby')or '').split(),'Date caption description is not associated')
        need(chosen.strftime('%d-%m-%Y')in await caption.inner_text(),'Initial ISO date was not described as DD-MM-YYYY')
        changed=chosen+timedelta(days=1)
        await date_input.fill(changed.isoformat());await date_input.dispatch_event('change')
        need(await date_input.input_value()==changed.isoformat()and changed.strftime('%d-%m-%Y')in await caption.inner_text(),'Changing native ISO date did not update DD-MM caption')
        await date_input.fill(original_iso);await date_input.dispatch_event('change')
        need(await date_input.input_value()==original_iso,'Native date payload was not preserved')
       if name in('service-form','goods-form'):
        form=page.locator('#main-content form:visible').first
        fields=await form.locator('input:not([type=hidden]):visible,select:visible').count()
        need(fields>=5,'Usable input structure missing')
        first=form.locator('input:not([type=hidden]):visible,select:visible').first
        await first.focus();await page.keyboard.press('Tab')
        need(await form.evaluate('(f)=>f.contains(document.activeElement)'),'Keyboard focus escaped form unexpectedly')
       if name in('service-unpaid','service-partial','service-historical','goods-detail'):
        money_layout=await page.evaluate("""()=>{
         const visible=e=>!!e.getClientRects().length;
         const box=e=>{const r=e.getBoundingClientRect();return{left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width}};
         const textBox=e=>{const r=document.createRange();r.selectNodeContents(e);const rects=[...r.getClientRects()].filter(x=>x.width>0&&x.height>0);return{rows:[...new Set(rects.map(x=>Math.round(x.top*10)/10))].length,left:Math.min(...rects.map(x=>x.left)),right:Math.max(...rects.map(x=>x.right))}};
         const amounts=[...document.querySelectorAll('.sales-document .sales-amounts dd')].filter(visible).map(e=>({text:e.textContent.trim(),box:box(e),card:box(e.parentElement),textBox:textBox(e),scrollWidth:e.scrollWidth,clientWidth:e.clientWidth}));
         const numeric=[];
         for(const table of document.querySelectorAll('.sales-document table')){
          if(!visible(table))continue;
          const columns=[...table.querySelectorAll('thead th')].map(e=>e.textContent.trim().replace(/\s+/g,' '));
          const region=table.closest('.table-wrap');
          for(const row of table.querySelectorAll('tbody tr'))[...row.children].forEach((e,i)=>{
           if(e.tagName!=='TD'||!visible(e)||!/^(Jumlah|Harga per satuan|Total|Debit|Kredit)$/i.test(columns[i]||''))return;
           numeric.push({column:columns[i],text:e.textContent.trim(),whiteSpace:getComputedStyle(e).whiteSpace,box:box(e),textBox:textBox(e),scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,region:region?{box:box(region),overflowX:getComputedStyle(region).overflowX,scrollWidth:region.scrollWidth,clientWidth:region.clientWidth}:null});
          });
         }
         return{amounts,numeric,documentWidth:document.documentElement.scrollWidth,viewport:innerWidth};
        }""")
        metrics['money_layout']=money_layout
        (out/(str(width)+'-'+theme+'-'+name+'-money-layout.json')).write_text(json.dumps(money_layout,indent=2))
        need(money_layout['amounts'],'Invoice amount summary missing '+name)
        for amount in money_layout['amounts']:
         need(amount['textBox']['rows']==1,'Summary amount wraps onto multiple lines '+name+': '+amount['text'])
         need(amount['scrollWidth']<=amount['clientWidth']+1 and amount['textBox']['left']>=amount['card']['left']-1 and amount['textBox']['right']<=amount['card']['right']+1,'Summary amount escapes its card '+name+': '+amount['text'])
        if width==390 and len(money_layout['amounts'])>1:
         cards=[x['card']for x in money_layout['amounts']]
         need(all(abs(cards[i]['left']-cards[0]['left'])<=1 and cards[i]['top']>=cards[i-1]['bottom']-1 for i in range(1,len(cards))),'Phone amount summaries must stack as one column '+name)
        need(len(money_layout['numeric'])>=2,'Expected numeric detail cells '+name)
        for cell in money_layout['numeric']:
         need(cell['whiteSpace']=='nowrap'and cell['textBox']['rows']==1,'Numeric detail cell wraps '+name+': '+cell['column']+' '+cell['text'])
         need(cell['scrollWidth']<=cell['clientWidth']+1 and cell['textBox']['left']>=cell['box']['left']-1 and cell['textBox']['right']<=cell['box']['right']+1,'Numeric text escapes its cell '+name+': '+cell['text'])
         region=cell['region']
         need(region and region['overflowX']in('auto','scroll')and region['box']['left']>=-1 and region['box']['right']<=width+1,'Wide numeric table is not contained in a horizontal-scroll region '+name)
        need(money_layout['documentWidth']<=width+1,'Money table widens the document '+name)
       contrast=await page.locator('.sales-secondary:visible,.sales-search button:visible').evaluate_all("""es=>es.map(e=>{const s=getComputedStyle(e);return{text:e.textContent,color:s.color,background:s.backgroundColor}})""")
       for v in contrast:
        def lum(color):
         import re
         c=[int(x)/255 for x in re.findall(r'\d+',color)[:3]]
         need(len(c)==3,'Unknown computed color')
         return sum(a*b for a,b in zip([x/12.92 if x<=.04045 else((x+.055)/1.055)**2.4 for x in c],[.2126,.7152,.0722]))
        a,b=lum(v['color']),lum(v['background']);v['ratio']=(max(a,b)+.05)/(min(a,b)+.05)
        need(v['ratio']>=4.5,'Secondary control contrast below4.5 '+name)
       await page.screenshot(path=str(screens/(str(width)+'-'+theme+'-'+name+'-viewport.png')),full_page=False)
       await page.screenshot(path=str(screens/(str(width)+'-'+theme+'-'+name+'-full.png')),full_page=True)
       checks.append(dict(case=name,width=width,theme=theme,metrics=metrics,contrast=contrast,status='PASS_PRESENTATION_ONLY'))
      # Actual links, not tab emulation. No business writer is submitted.
      await page.goto(origin+'/penjualan')
      await page.locator('#main-content nav[aria-label="Jenis Tagihan"] a[href="/penjualan/barang"]').click()
      await page.wait_for_url(origin+'/penjualan/barang')
      jasa_link=page.locator('#main-content nav[aria-label="Jenis Tagihan"] a[href="/penjualan"]')
      await jasa_link.focus();await page.keyboard.press('Enter')
      await page.wait_for_url(origin+'/penjualan')
      await page.locator('#main-content nav[aria-label="Jenis Tagihan"] a[href="/penjualan/barang"]').click()
      await page.wait_for_url(origin+'/penjualan/barang')
      need(not await page.locator('#page-back').is_visible(),'A root invoice list must not invent a Back destination')
      await page.locator('#main-content nav[aria-label="Jenis Tagihan"] a[href="/penjualan"]').click();await page.wait_for_url(origin+'/penjualan')
      await page.locator('#main-content nav[aria-label="Jenis Tagihan"] a[href="/penjualan/barang"]').click()
      await page.wait_for_url(origin+'/penjualan/barang')
      await page.get_by_role('link',name='Tambah Faktur Barang',exact=True).click();await page.wait_for_url(origin+'/penjualan/barang/baru')
      need(await page.locator('#page-back').is_visible(),'Nested Goods form must expose its real parent Back')
      await page.locator('#page-back').focus();await page.keyboard.press('Enter');await page.wait_for_url(origin+'/penjualan/barang')
      await page.get_by_role('link',name='Tambah Faktur Barang',exact=True).click();await page.wait_for_url(origin+'/penjualan/barang/baru')
      await page.locator('#main-content a[data-stock-cancel]:visible').click();await page.wait_for_url(origin+'/penjualan/barang')
      # General reports start in Laporan; report pages have no invoice tabs.
      await page.goto(origin+'/laporan')
      link=page.locator('#main-content a[href="/penjualan/piutang"]')
      await link.focus();await page.keyboard.press('Enter')
      await page.wait_for_url(origin+'/penjualan/piutang')
      need(not await page.locator('#main-content nav[aria-label="Jenis Tagihan"]').count(),'Report still renders operational invoice tabs')
      need(not await page.locator('#main-content nav[aria-label="Laporan Penjualan"]').count(),'Duplicate report navigation remains')
      await page.locator('#page-back').click();await page.wait_for_url(origin+'/laporan')
      checks.append(dict(case='page-navigation-add-cancel',width=width,theme=theme,status='PASS_PRESENTATION_ONLY',list_to_form_clicks=2,canonical_steps=['Jasa','Barang','Faktur Jasa sibling Enter','Jasa','Barang','Kembali visible','Jasa','Barang','Tambah','Batal','Laporan catalogue','Piutang Pelanggan Enter','Kembali to Laporan']))
      # Actual catalogue return context, with an unchanged report URL.
      filtered='/laporan?q=utang&kategori=Pembelian'
      await page.goto(origin+filtered)
      link=page.locator('#main-content a[href="/pembelian/utang"]')
      await link.focus();await page.keyboard.press('Enter');await page.wait_for_url(origin+'/pembelian/utang')
      need(not await page.locator('#main-content [data-purchase-navigation]').count(),'Supplier report retained operational tabs')
      await page.locator('#page-back').wait_for(state='visible')
      await page.locator('#page-back').focus();await page.keyboard.press('Enter');await page.wait_for_url(origin+filtered)
      need(await page.locator('#main-content input[name=q]').input_value()=='utang','Supplier report Back lost filter')
      checks.append(dict(case='supplier-report-catalogue-filtered-back',width=width,theme=theme,status='PASS_PRESENTATION_ONLY'))
      # Controlled fixture409 only: verifies native form submission/error presentation, not accounting validation.
      await page.goto(origin+'/penjualan/'+str(SID))
      await page.locator('.sales-payment summary').click()
      form=page.locator('.sales-payment form')
      await form.locator('[name=tanggal]').fill(DAY.isoformat());await form.locator('[name=rekening]').select_option('1100');await form.locator('[name=jumlah]').fill('9999999.00')
      async with page.expect_response(lambda r:r.request.method=='POST')as observed:await form.get_by_role('button',name='Catat penerimaan',exact=True).click()
      need((await observed.value).status==409,'Controlled fixture did not return409')
      await page.wait_for_url(origin+'/penjualan/'+str(SID)+'/terima')
      alert=page.locator('.sales-payment [role=alert]');need(await alert.evaluate('(e)=>e===document.activeElement'),'HTTP409 focus not on error')
      need(await form.count()==1,'Receipt form lost after controlled409')
      need(await form.locator('[name=jumlah]').input_value()=='9999999.00'and await form.locator('[name=rekening]').input_value()=='1100','HTTP409 lost input values')
      await page.screenshot(path=str(screens/(str(width)+'-'+theme+'-receipt409-focus.png')),full_page=False)
      checks.append(dict(case='controlled-fixture409-focus-retention',width=width,theme=theme,status='PASS_PRESENTATION_ONLY'))
     except BaseException:
      await page.screenshot(path=str(screens/(str(width)+'-'+theme+'-FAILURE-viewport.png')),full_page=False)
      (out/(str(width)+'-'+theme+'-FAILURE.html')).write_text(await page.content())
      raise
     finally:await context.close()
  finally:await browser.close()
 need(not console,'Browser pageerror: '+repr(console))
 need(not external,'Unexpected browser request: '+repr(external))
 return dict(status='PASS_SCOPED_SYNTHETIC_PRESENTATION',browser_version=browser_version,playwright_version=importlib.metadata.version('playwright'),checks=checks,pageerrors=console,blocked_requests=external,writer_proof=False,postgres_rls_proof=False,hosted_proof=False,framework='actual source renderers + web._page/_stream_page; declared mocked reads only',request_log=log)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--repo',required=True);ap.add_argument('--out',required=True);ap.add_argument('--generate-only',action='store_true');a=ap.parse_args()
 out=pathlib.Path(a.out).resolve();out.mkdir(parents=True,exist_ok=False)
 manifest=generate(a.repo,out)
 if a.generate_only:print(json.dumps(dict(status='GENERATED_ONLY_NO_BROWSER_SERVER_DB',cases=len(manifest['cases']),manifest_sha=hashlib.sha256((out/'FIXTURES.json').read_bytes()).hexdigest())));return
 # Default browser mode explicitly blocked on Mac; run authorized Linux targeted job.
 need(__import__('platform').system()=='Linux','Browser mode is reserved for the authorized Linux runner; use --generate-only on Mac')
 log=[]
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*a):pass
  def reply(self,name,status=None):
   spec=manifest['cases'][name];raw=pathlib.Path(spec['file']).read_bytes()
   self.send_response(spec['status']if status is None else status);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
  def do_GET(self):
   path=urlsplit(self.path).path
   name=next((n for n,s in manifest['cases'].items()if s['path']==self.path),None)
   if name is None:name=next((n for n,s in manifest['cases'].items()if s['path']==path),None)
   if path.startswith('/cases/'):name=path.split('/')[-1].removesuffix('.html')
   log.append(dict(method='GET',path=path))
   if name not in manifest['cases']:self.send_error(404);return
   self.reply(name)
  def do_POST(self):
   path=urlsplit(self.path).path;size=int(self.headers.get('Content-Length','0'))
   log.append(dict(method='POST',path=path,controlled_fixture_error_only=True))
   if path!='/penjualan/'+str(SID)+'/terima'or not 0<size<=16384:self.send_error(405);return
   fields=parse_qs(self.rfile.read(size).decode(),keep_blank_values=True)
   if any(fields.get(k)!=[v]for k,v in [('tanggal',DAY.isoformat()),('rekening','1100'),('jumlah','9999999.00')]):self.send_error(422,'Fixture input mismatch');return
   self.reply('service-receipt-error',409)
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 try:
  report=asyncio.run(browser_checks(manifest,out,'http://127.0.0.1:'+str(server.server_port),log))
  from compiled_delta import verify as verify_compiled_ui
  compiled=asyncio.run(verify_compiled_ui(a.repo,out))
  report['compiled_ui_delta']=dict(status=compiled['status'],checks=len(compiled['checks']),evidence='compiled-ui/REPORT.json')
  report['fixture_manifest_sha']=hashlib.sha256((out/'FIXTURES.json').read_bytes()).hexdigest()
  (out/'REPORT.json').write_text(json.dumps(report,indent=2));print(json.dumps(dict(status=report['status'],checks=len(report['checks']),browser=report['browser_version'])))
 except BaseException:
  (out/'FAILURE.json').write_text(json.dumps(dict(status='FAIL_PRESENTATION_QA',trace=traceback.format_exc(),request_log=log),indent=2));raise
 finally:server.shutdown();server.server_close();thread.join(timeout=5)
if __name__=='__main__':main()

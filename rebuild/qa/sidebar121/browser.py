"""Only sidebar presentation/interaction on synthetic local-file HTML."""
import asyncio,base64,hashlib,json,os,runpy,shutil,tempfile
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[3]
async def main():
 assert os.getenv('GITHUB_ACTIONS')=='true'and os.getenv('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.getenv('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.getenv('GITHUB_REF')=='refs/heads/diag/sidebar121-qa'
 assert not any(k.startswith(('PG','RAILWAY_','LAJUR_'))for k in os.environ)
 import subprocess
 assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==os.environ['CANDIDATE_SHA']
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text());assert event['repository']['private']and event['after']==os.environ['CANDIDATE_SHA']
 side=runpy.run_path(str(ROOT/'rebuild/app/sidebar.py'))
 links=''.join('<a href="/fixture-'+str(i)+'">Menu pemeriksaan '+str(i)+'</a>'for i in range(1,61))
 html='<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Uji sidebar Lajur</title><style>*{box-sizing:border-box}body{margin:0;font:15px system-ui;background:#f4f7f5;color:#183c30}.app{min-height:100vh;display:grid;grid-template-columns:240px minmax(0,1fr)}.workspace{min-width:0}.topbar{padding:18px 26px;background:white;display:flex;justify-content:space-between;align-items:center}main{padding:26px;min-height:1800px}.table-wrap{overflow:auto}table{width:100%;min-width:580px;background:white;border-collapse:collapse}td,th{padding:16px;text-align:left;border-bottom:1px solid #dbe5df}button{font:inherit;border-radius:8px;padding:12px}'+side['SIDEBAR_STYLE']+'</style><body><a class="skip-link" href="#main-content">Lewati menu</a><div class="app"><aside class="sidebar" id="sidebar-host"><div class="brand">Lajur</div><nav id="main-navigation" aria-label="Navigasi utama"><span class="nav-title">Pembukuan</span>'+links+'</nav></aside><section class="workspace"><header class="topbar"><button id="menu-toggle" hidden aria-expanded="false">Menu</button><b class="company">Perusahaan Uji</b><span>Indonesia</span></header><main id="main-content"><h1>Daftar transaksi</h1><p>Data sintetis untuk memeriksa navigasi.</p><div class="table-wrap"><table><thead><tr><th>Nomor</th><th>Tanggal</th><th>Jumlah</th><th>Status</th></tr></thead><tbody>'+''.join('<tr><td>TRX-'+str(i).zfill(4)+'</td><td>16 Desember</td><td>Rp1.000.000</td><td>Selesai</td></tr>'for i in range(1,9))+'</tbody></table></div></main></section></div><dialog class="navigation-dialog" id="navigation-dialog" aria-labelledby="drawer-title"><div class="drawer-header"><h2 id="drawer-title">Menu utama</h2><button id="menu-close">Tutup</button></div><div class="drawer-navigation" id="drawer-navigation"></div></dialog>'+side['NAVIGATION_SCRIPT']+'</body></html>'
 root=Path(tempfile.mkdtemp(prefix='lajur-sidebar121-',dir=os.environ['RUNNER_TEMP']));assert root.parent==Path(os.environ['RUNNER_TEMP'])
 path=root/'sidebar.html';path.write_text(html);checks=[];shots=[]
 async def shot(page,name):
  data=await page.screenshot(full_page=False);shots.append(dict(name=name,sha256=hashlib.sha256(data).hexdigest(),base64=base64.b64encode(data).decode()))
 async def drag(page,delta):
  h=page.get_by_role('separator',name='Lebar menu utama');b=await h.bounding_box();assert b
  await page.mouse.move(b['x']+b['width']/2,b['y']+b['height']/2)
  await page.mouse.down();await page.mouse.move(b['x']+b['width']/2+delta,b['y']+b['height']/2,steps=8);await page.mouse.up()
 async def width(page):return await page.locator('#sidebar-host').evaluate('(e)=>e.getBoundingClientRect().width')
 try:
  async with async_playwright()as p:
   browser=await p.chromium.launch(executable_path=os.environ['CHROME_BIN'],headless=True,args=['--disable-background-networking'])
   context=await browser.new_context(viewport=dict(width=1366,height=850))
   await context.route('**/*',lambda route:route.continue_()if route.request.url.startswith('file:')else route.abort())
   page=await context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   await page.goto(path.as_uri())
   assert round(await width(page))==240
   assert await page.locator('#main-navigation').evaluate('(e)=>getComputedStyle(e).scrollbarWidth')=='none'
   await page.locator('#main-navigation').evaluate('(e)=>{e.scrollTop=e.scrollHeight}')
   assert await page.locator('#main-navigation a').last.is_visible()
   check=await page.locator('#main-navigation').evaluate('(e)=>{const a=e.lastElementChild.getBoundingClientRect(),r=e.getBoundingClientRect();return a.bottom<=r.bottom+1&&a.top>=r.top}')
   assert check;checks.append('desktop long navigation scrolls to last item with scrollbar hidden')
   await drag(page,80);assert abs(await width(page)-320)<=1
   await page.reload();assert abs(await width(page)-320)<=1
   checks.append('desktop1366 drag and reload retain320px width')
   h=page.get_by_role('separator',name='Lebar menu utama');await h.focus();await page.keyboard.press('ArrowRight');assert round(await width(page))==328
   await page.keyboard.press('Home');assert round(await width(page))==200
   await page.keyboard.press('End');assert round(await width(page))==400
   await page.keyboard.press('Enter');assert round(await width(page))==240
   checks.append('focusable separator supports ArrowRight Home End and default reset')
   await shot(page,'desktop1366')
   await page.set_viewport_size(dict(width=1024,height=850));await drag(page,400)
   maximum=float(await h.get_attribute('aria-valuemax'));assert abs(await width(page)-maximum)<=1
   assert await page.locator('.workspace').evaluate('(e)=>e.getBoundingClientRect().width')>=479
   await h.focus();await page.keyboard.press('ArrowLeft');assert abs(await width(page)-(maximum-8))<=1
   checks.append('desktop1024 range clamps and keeps main content usable')
   await shot(page,'desktop1024')
   await page.set_viewport_size(dict(width=390,height=844))
   assert not await h.is_visible()
   await page.evaluate('scrollTo(0,90)')
   await page.locator('#menu-toggle').click();assert await page.locator('#navigation-dialog').evaluate('(e)=>e.open')
   assert await page.locator('#main-navigation').evaluate('(e)=>e.parentElement.id')=='drawer-navigation'
   assert await page.locator('#main-navigation').evaluate('(e)=>getComputedStyle(e).scrollbarWidth')!='none'
   await page.locator('#main-navigation').evaluate('(e)=>e.scrollTop=e.scrollHeight')
   assert await page.locator('#main-navigation').evaluate('(e)=>e.lastElementChild.getBoundingClientRect().bottom<=e.getBoundingClientRect().bottom+1')
   await shot(page,'mobile390-drawer')
   await page.locator('#menu-close').click();assert not await page.locator('#navigation-dialog').evaluate('(e)=>e.open')
   assert await page.evaluate('document.body.style.position')==''
   checks.append('mobile390 retains drawer scrollbar scrolling and close without desktop divider')
   assert not errors,errors
   await context.close()
   blocked=await browser.new_context(viewport=dict(width=1366,height=850))
   await blocked.add_init_script("Storage.prototype.getItem=function(){throw new Error('Owned fixture storage unavailable')};Storage.prototype.setItem=function(){throw new Error('Owned fixture storage unavailable')}")
   page=await blocked.new_page();await page.goto(path.as_uri());await drag(page,60)
   assert round(await width(page))==300
   checks.append('drag works when browser storage reads and writes fail')
   await blocked.close();await browser.close()
  for item in shots:print('SIDEBAR121_SCREENSHOT='+json.dumps(item),flush=True)
  print('SIDEBAR121_RESULT='+json.dumps(dict(status='VERIFIED_SYNTHETIC_BROWSER_COMPONENT',checks=checks,product_blob=hashlib.sha1(b'blob '+str((ROOT/'rebuild/app/sidebar.py').stat().st_size).encode()+bytes([0])+(ROOT/'rebuild/app/sidebar.py').read_bytes()).hexdigest(),screenshots=[{k:v for k,v in x.items()if k!='base64'}for x in shots],limits=['Actual sidebar source with synthetic page shell and fake menu data','Chromium only, not hosted authenticated Safari or financial/backend QA'],database_writes=False,full_ci=False)),flush=True)
 finally:
  assert root.name.startswith('lajur-sidebar121-')and root.parent==Path(os.environ['RUNNER_TEMP'])and not root.is_symlink()
  shutil.rmtree(root);print('OWNED_SIDEBAR121_FIXTURE_REMOVED',flush=True)
if __name__=='__main__':asyncio.run(main())

"""Scoped journal presentation browser delta on the existing private Actions runner."""
import asyncio,contextlib,hashlib,json,os,platform,subprocess,sys,threading
from datetime import date
from html import escape
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl,urlsplit
from uuid import UUID
from unittest.mock import patch
BASE="ac34b96153e8168e0cb57c0c4d8d7ed950608db5"
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(os.environ["RUNNER_TEMP"])/"journal143-evidence"
assert platform.system()=="Linux" and os.environ.get("GITHUB_ACTIONS")=="true"
assert os.environ.get("GITHUB_REPOSITORY")=="hadimulyautama/lajur"
assert not OUT.exists() and not OUT.is_symlink()
OUT.mkdir(mode=0o700)
allowed={"rebuild/app/jurnal_umum_tampilan.py","rebuild/qa/journal143/browser_delta.py",".github/workflows/journal143-visual.yml","docs/qa/journal143/REVIEW.md","rebuild/tests/test_jurnal_umum.py"}
changed=set(subprocess.check_output(["git","diff","--name-only",BASE,"HEAD"],text=True,cwd=ROOT).splitlines())
assert changed<=allowed and "rebuild/app/jurnal_umum_tampilan.py" in changed
subprocess.run(["git","diff","--exit-code",BASE,"HEAD","--","rebuild/app/web.py","rebuild/app/sidebar.py","rebuild/app/jurnal_umum_web.py","rebuild/app/list_paging.py","rebuild/app/list_paging_client.py","rebuild/app/daftar_transaksi_mobile.py","rebuild/app/report_catalog_web.py","frontend"],cwd=ROOT,check=True)
sys.path.insert(0,str(ROOT/"rebuild"))
from app import web,db,header_navigasi as header,report_catalog_web as catalog,frontend_assets
from app import jurnal_umum_tampilan as view,list_paging as paging
# Build only the unchanged artifact needed to exercise real catalogue focus.
# The helper's original Linux/private-repo/path controls remain intact.
sys.path.insert(0,str(ROOT/"rebuild/qa/penjualan_ux"))
from compiled_delta import build_frontend
BUILD_OUT=Path(os.environ["RUNNER_TEMP"]).resolve()/"lajur-sales-ui-evidence"
assert not BUILD_OUT.exists() and not BUILD_OUT.is_symlink()
BUILD_OUT.mkdir()
compiled_root,compiled_assets,unused_markup,build_metadata=build_frontend(ROOT,BUILD_OUT)
DIST=compiled_root/"dist"
ACTOR=UUID(int=1);COMPANY=UUID(int=2);SESSION=(ACTOR,COMPANY,"synthetic-only")
rows=[dict(id=UUID(int=100+i),akar_id=UUID(int=200+i),tanggal=date(2026,12,17),nomor="JU-QA-"+str(i+1).zfill(3),referensi=("Referensi sintetis <script>nonaktif</script> "+"長い参照 "*40 if i==0 else "Referensi sintetis "+str(i+1)),aksi="balik" if i==1 else "buat",baris=[dict(akun="1100",debit=1234567890123+i,kredit=0),dict(akun="3000",debit=0,kredit=1234567890123+i)],nomor_jurnal="JU-QA-"+str(i+1).zfill(3),nomor_versi="Versi QA" if i==1 else "") for i in range(21)]
class Identity:
 def execute(self,sql,args):
  assert sql.startswith("SELECT c.nama,u.email"),"Unexpected fixture query"
  return self
 def fetchone(self):return ("Perusahaan sintetis","qa@example.invalid",1)
def blocked(*a,**k):raise AssertionError("Real database forbidden in presentation fixture")
entry=next(r for r in catalog.DESCRIPTORS if r[0]=="jurnal-umum")
items=[dict(id=entry[0],title=entry[1],category=entry[2],description=entry[3],href=entry[4])]
def render(url):
 u=urlsplit(url);pairs=tuple(parse_qsl(u.query));q=dict(pairs);path=u.path
 size=int(q.get("per_page","20"));page=int(q.get("page","1"))
 assert size in (10,20,50,100) and 1<=page<=3
 logical="/jurnal-umum" if path.startswith("/__qa__/") else path
 token=paging._current.set(paging.Preferences(size,logical,pairs))
 try:
  with patch.dict(os.environ,{"LAJUR_POSTING_ENABLED":"1","LAJUR_JURNAL_MANUAL_ENABLED":"1","LAJUR_FRONTEND_DIST":str(DIST)}),patch.object(db,"identitas",return_value=contextlib.nullcontext(Identity())),patch.object(db,"perusahaan",side_effect=blocked),header.page_context(logical):
   if path=="/laporan":title="Laporan";content=catalog.content(SESSION,items,"","Semua")
   elif path=="/jurnal-umum":title="Jurnal Umum";content=view.listing(rows[(page-1)*size:(page-1)*size+size+1],page,general=True)
   elif path=="/jurnal-manual":title="Jurnal Manual";content=view.listing(rows[:size+1],page)
   elif path.startswith("/jurnal/"):
    row=next(r for r in rows if "/jurnal/"+str(r["id"])==path)
    title="Detail Jurnal";content=view.legacy_detail(dict(row,jurnal_id=row["id"]),csrf="",company=COMPANY,posting_enabled=False)
   elif path=="/__qa__/empty":title="Jurnal Umum";content=view.listing([],1,general=True)
   elif path=="/__qa__/loading":title="Jurnal Umum";content=view.listing([],1,loading=True,general=True)
   elif path=="/__qa__/error":title="Jurnal Umum";content='<section class="panel state" role="alert"><p>Data belum dapat ditampilkan. Periksa perusahaan dan coba lagi.</p><a href="/jurnal-umum">Coba lagi</a></section>'
   else:return None
   return web._page(title,content,SESSION).body
 finally:paging._current.reset(token)
requests=[]
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_POST(self):self.send_error(405)
 def do_GET(self):
  requests.append(self.path)
  file=compiled_assets.get(urlsplit(self.path).path)
  if file is not None:
   body=file.read_bytes();self.send_response(200);self.send_header("Content-Type","text/javascript" if file.suffix==".js" else "text/css");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body);return
  try:body=render(self.path)
  except Exception as exc:
   self.send_error(500,type(exc).__name__);return
  if body is None:self.send_error(404);return
  self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(body)
async def run(origin):
 from playwright.async_api import async_playwright
 checks=[];errors=[];blocked_requests=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True,executable_path=os.environ["CHROME_BIN"])
  try:
   for width in (360,390):
    for theme in ("light","dark"):
     context=await browser.new_context(viewport=dict(width=width,height=900),service_workers="block")
     await context.add_init_script('localStorage.setItem("lajur.theme.v1",'+json.dumps(theme)+')')
     async def guard(route,request):
      if request.url.startswith(origin+"/") and request.method=="GET":await route.continue_()
      else:blocked_requests.append(request.method+" "+urlsplit(request.url).path);await route.abort()
     await context.route("**/*",guard)
     try:
      page=await context.new_page();page.set_default_timeout(5000);page.set_default_navigation_timeout(15000);page.on("pageerror",lambda e:errors.append(str(e)))
      response=await page.goto(origin+"/laporan");assert response.status==200
      await page.locator("#report-catalog .report-catalog").wait_for()
      await page.locator('#main-content a[href="/jurnal-umum"]').click();await page.wait_for_url(origin+"/jurnal-umum")
      panel=page.locator(".journal-report");await panel.wait_for()
      assert not await page.locator('#main-navigation a[href="/jurnal-umum"]').count()
      assert await page.locator('#main-navigation a[href="/jurnal-manual"]').count()==1
      assert await page.locator('#main-navigation a[href="/laporan"]').get_attribute("aria-current")=="page"
      assert await page.locator(".journal-report th").all_text_contents()==["Nomor jurnal","Referensi","Tanggal","Total debit"]
      assert not await page.locator('.journal-report a[href$="/baru"]').count()
      assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
      assert "<script>nonaktif</script>" in await panel.inner_text()
      if width>760:
       assert await page.locator(".transaction-desktop").first.is_visible()
       assert await page.locator(".transaction-mobile-card").first.is_hidden()
       assert await page.locator(".journal-list td.number").first.evaluate("(e)=>getComputedStyle(e).textAlign")=="right"
      else:
       card=page.locator(".transaction-mobile-card").first
       assert await card.is_visible()
       assert await card.locator(".transaction-party").inner_text()=="JU-QA-001"
       assert (await card.locator(".transaction-number").inner_text()).startswith("Referensi:")
       columns=await card.evaluate("(e)=>getComputedStyle(e).gridTemplateColumns")
       assert len(columns.split())==1,repr(columns)
       assert await page.locator(".transaction-desktop").first.is_hidden()
      target='/jurnal/'+str(rows[0]["id"])
      link=page.locator('.journal-report a[href="'+target+'"]:visible').first
      await link.focus();await page.keyboard.press("Enter");await page.wait_for_url(origin+target)
      assert await page.locator("#main-content table th").all_text_contents()==["Akun","Debit","Kredit"]
      assert not await page.locator('#main-content form[method="post"]').count()
      back=page.locator("#page-back");assert "/jurnal-umum" in await back.get_attribute("href")
      await back.focus();await page.keyboard.press("Enter");await page.wait_for_url("**/jurnal-umum*")
      await page.wait_for_function("(p)=>document.activeElement?.getAttribute('href')===p",arg=target,timeout=3000)
      await page.locator('#page-back').click();await page.wait_for_url("**/laporan*")
      await page.locator("#report-catalog .report-catalog").wait_for()
      await page.wait_for_function("document.activeElement?.getAttribute('href')==='/jurnal-umum'",timeout=3000)
      await page.locator('#main-content a[href="/jurnal-umum"]').click()
      if width>760:
       await page.locator(".list-paging nav a").filter(has_text="Berikutnya").click();await page.wait_for_url("**page=2")
       assert await page.locator("tr[data-transaction-row]").count()==1
      else:
       await page.locator(".list-paging").scroll_into_view_if_needed()
       more=page.locator(".list-more")
       if await more.count() and await more.is_visible() and await more.is_enabled():await more.click()
       await page.wait_for_function("document.querySelectorAll('tr[data-transaction-row]').length===21")
       keys=await page.locator("tr[data-transaction-row]").evaluate_all("(rs)=>rs.map(r=>r.dataset.rowKey)")
       assert len(keys)==len(set(keys))==21
      await page.screenshot(path=str(OUT/(str(width)+"-"+theme+"-journal.png")),full_page=True)
      checks.append(dict(width=width,theme=theme,case="catalog-list-detail-keyboard-back-pagination",status="PASS"))
      for state in ("empty","loading","error"):
       response=await page.goto(origin+"/__qa__/"+state);assert response.status==200
       assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
       if state=="empty":assert await page.get_by_text("Belum ada jurnal terposting.",exact=True).is_visible()
       elif state=="loading":
        assert await page.locator(".journal-report").get_attribute("aria-busy")=="true"
        assert not await page.locator(".journal-report-state-row").count()
        assert await page.locator('.journal-report [role="status"]').evaluate("(e)=>e.getBoundingClientRect().width<=1 && e.getBoundingClientRect().height<=1")
       else:
        assert await page.get_by_role("alert").is_visible()
        await page.get_by_role("link",name="Coba lagi",exact=True).click();await page.locator(".journal-report").wait_for()
       checks.append(dict(width=width,theme=theme,case=state,status="PASS_PRESENTATION_ONLY"))
      await page.goto(origin+"/jurnal-manual")
      assert await page.locator(".journal-report").count()==0
      assert await page.get_by_role("link",name="Tambah Jurnal",exact=True).is_visible()
      checks.append(dict(width=width,theme=theme,case="manual-unchanged-entry",status="PASS"))
      await page.goto(origin+"/jurnal-umum")
      await page.emulate_media(media="print")
      assert await page.locator("caption").is_visible()
      assert await page.locator(".transaction-desktop").first.is_visible()
      checks.append(dict(width=width,theme=theme,case="print-media-existing-table",status="PASS"))
     except BaseException:
      await page.screenshot(path=str(OUT/(str(width)+"-"+theme+"-failure.png")),full_page=True)
      (OUT/"partial-checks.json").write_text(json.dumps(checks))
      raise
     finally:await context.close()
   assert not errors and not blocked_requests
   result=dict(status="PASS_JOURNAL143_VISUAL_DELTA",source=subprocess.check_output(["git","rev-parse","HEAD"],text=True,cwd=ROOT).strip(),reused_desktop=dict(run=49975088081,head="40721d36c35950a5fb6edfc1b8eb3f85959e0a07",width=1366,themes=["light","dark"],cases=12,evidence="Both desktop profiles completed before first mobile assertion; two desktop screenshots retained in artifact17079942585; final delta only strengthens selectors inside max-width760 media"),candidate_sha256=hashlib.sha256((ROOT/"rebuild/app/jurnal_umum_tampilan.py").read_bytes()).hexdigest(),checks=checks,errors=errors,blocked=blocked_requests,compiled_catalogue=build_metadata,limits=["Actual source renderers and header scripts; declared in-memory read records only","Presentation detail uses unchanged legacy_detail, not protected generic handler/RLS proof","Loading/error fixtures exercise unchanged visual markup, not actual streaming failure timing","Unchanged frontend artifact rebuilt for compiled-catalogue focus only; no frontend suite, full CI, DB/hosted writes or load","Print media CSS, not physical print or Safari/iPhone proof"])
   (OUT/"RESULT.json").write_text(json.dumps(result,indent=2))
   print("JOURNAL143_RESULT="+json.dumps(result),flush=True)
  finally:await browser.close()
server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:asyncio.run(run("http://127.0.0.1:"+str(server.server_port)))
except BaseException as exc:
 (OUT/"FAILURE.json").write_text(json.dumps(dict(type=type(exc).__name__,message=str(exc)[:1200],requests=requests)))
 raise
finally:
 server.shutdown();server.server_close();thread.join(timeout=5);assert not thread.is_alive()
 print("JOURNAL143_OWNED_SERVER_CLOSED_NO_DB_CREATED",flush=True)

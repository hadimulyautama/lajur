"""Real disposable Chromium -> closed fixture HTTPS -> ingress -> signed Rust -> PG.
Only login/company authentication POSTs allowed. No business write or hosted I/O.
"""
from pathlib import Path
from urllib.parse import urlsplit
import json,subprocess,re,hashlib,importlib.util,time
import httpx
from playwright.sync_api import expect
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux'];R=json.loads((W/'docs/qa/direct_return74/HTTP-AVAILABILITY-RESUME.json').read_text());assert R['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'
seed=json.loads((Q/'AVERAGE-SOURCE.json').read_text());CID=R['container'];U=r'[0-9a-f-]{36}';BASE='/api/v1/inventory/lot-conversions'
source=W.parent/'lajur-koreksi-pembayaran73-des10/tests/payment_correction73/browser_runtime.py';spec=importlib.util.spec_from_file_location('availability_browser_transport',source);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def allowed(path,method,scope_path=None):
 if method=='POST':return path in ['/login','/perusahaan']
 if method!='GET':return False
 return path in ['/login','/perusahaan','/jurnal-manual','/draf','/manufaktur/konversi','/manufaktur/konversi/baru','/favicon.ico']or bool(re.fullmatch('/static/lajur/assets/[A-Za-z0-9._-]+',path))or path in [BASE+'/'+x for x in ['bootstrap','warehouses','formulas','products','accounts','documents','availability','available-lots']]or bool(re.fullmatch(BASE+'/formulas/'+U,path))
class HTTP(m.ActualHTTP):
 def __init__(self,out,module='supplier71',runtime_receipt=None):
  self.rep=R;self.cid=CID;self.port=R['port'];self.out=out;self.path_guard=allowed;self.cookies=httpx.Cookies()
  meta=json.loads(subprocess.check_output(D+['inspect',CID]))[0];assert meta['Config']['Labels']['lajur.operation']==R['operation']and meta['State']['Running']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
  for name,pin in R['source_manifest'].items():
   p=W/'rebuild'/name if name.startswith('app/')else W/name if name.startswith('frontend/dist/')else W/'rebuild/start.py'if name=='start.py'else None
   if p is not None:assert hashlib.sha256(p.read_bytes()).hexdigest()==pin,'Source drift: '+name
m.ActualHTTP=HTTP;m.base.FOLDER=Q;m.base.ROOT=W;m.base.transport.allowed_fixture_path=lambda path,module='supplier71',method='GET':allowed(path,method)
class Browser(m.Browser):
 def login(self):
  p=self.page;self.goto('/login');a=json.loads(subprocess.check_output(D+['exec',CID,'cat','/tmp/lajur-native68/runtime74/auth.private.json']))['web_logins']['b']
  p.get_by_label('Email',exact=True).fill(a['email']);p.get_by_label('Kata sandi',exact=True).fill(a['password'])
  with p.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/login')as response:p.get_by_role('button',name='Masuk ke Lajur',exact=True).click()
  assert response.value.status==303;p.wait_for_url(re.compile(re.escape(m.ORIGIN)+r'/(?:draf|jurnal-manual|perusahaan)(?:\?.*)?$'));self.goto('/perusahaan');p.get_by_label('Perusahaan',exact=True).select_option(seed['company'])
  with p.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/perusahaan')as response:p.get_by_role('button',name='Masuk ke perusahaan',exact=True).click()
  assert response.value.status==303;p.wait_for_url(re.compile(re.escape(m.ORIGIN)+r'/(?:draf|jurnal-manual|perusahaan)(?:\?.*)?$'));self.event('Genuine normal login and company selection')
report=dict(status='STARTED',runtime_source_sha256=R['source_sha256'],profile=R['profile'],cases=[],full_ci=False,beta_touched=False,business_posts_allowed=False);out=Q/'BROWSER.json';assert not out.exists()
def save():out.write_text(json.dumps(report,indent=2)+'\n')
save()
try:
 for width in [1366,390]:
  with Browser('STOCK-'+str(width),width,'b')as b:
   b.login();p=b.page;b.goto('/manufaktur/konversi/baru');p.get_by_role('combobox',name='Gudang',exact=True).click();p.get_by_role('option',name='QA-SIAP · Gudang stok siap',exact=True).click()
   p.get_by_role('combobox',name='Produk dan formula',exact=True).click();start=time.monotonic();p.get_by_role('option',name='QA-SIAP-PK · Beras PK pembanding stok siap',exact=True).click()
   expect(p.locator('.conversion-stock-readiness').first.get_by_text('10.000,025 kg',exact=True)).to_be_visible();elapsed=round((time.monotonic()-start)*1000,1)
   expect(p.locator('.conversion-stock-readiness')).to_have_count(2)
   p.get_by_label('Jumlah bahan 1 (kg)',exact=True).fill('10000');p.get_by_label('Jumlah bahan 2 (g)',exact=True).fill('0.001');p.get_by_label('Hasil utama aktual (kg)',exact=True).fill('6700')
   expect(p.locator('.conversion-stock-readiness').get_by_text('10.000,000001 kg',exact=True)).to_have_count(2);expect(p.locator('.conversion-stock-readiness').get_by_text('0,024999 kg',exact=True)).to_have_count(2)
   overflow=p.evaluate('document.documentElement.scrollWidth>innerWidth');assert not overflow
   assert p.get_by_role('button',name='Simpan Konversi',exact=True).is_disabled()
   p.screenshot(path=str(b.out/'stock-ready.png'),full_page=True)
   p.get_by_label('Tanggal konversi',exact=True).fill('2026-12-10');expect(p.get_by_text('Tanggal mendahului aktivasi biaya persediaan.',exact=True)).to_have_count(2)
   expect(p.get_by_label('Jumlah bahan 1 (kg)',exact=True)).to_have_value('10000');expect(p.get_by_label('Jumlah bahan 2 (g)',exact=True)).to_have_value('0.001')
   p.get_by_label('Tanggal konversi',exact=True).fill(seed['day']);expect(p.locator('.conversion-stock-readiness').get_by_text('10.000,025 kg',exact=True)).to_have_count(2)
   p.once('dialog',lambda dialog:dialog.accept());p.get_by_role('button',name='Batal',exact=True).click();p.wait_for_url(m.ORIGIN+'/manufaktur/konversi');assert not b.rep['page_errors']and not b.rep['external_requests'];assert not any(x.get('method')=='POST'and x.get('path','').startswith('/api/')for x in b.rep['http'])
   b.rep['status']='PASS_ACTUAL_DATED_STOCK_FORM_READONLY';b.save();report['cases'].append(dict(width=width,formula_click_to_readiness_ms=elapsed,timing_includes_disposable_https_docker_bridge=True,duplicate_sku_shared_usage=True,historical_guard=True,cancel_no_business_write=True,horizontal_overflow=False,browser='Chromium'));save()
 report['status']='PASS_ACTUAL_HTTP_RUST_POSTGRES_CHROMIUM_1366_390';save();print(json.dumps(report))
except BaseException as e:report.update(status='FAIL_STOP_READBACK',error_type=type(e).__name__,error=str(e)[:1500]);save();raise

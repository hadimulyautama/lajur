"""Actual browser/app/PG contract; one lifecycle split across desktop and phone.
No mocked responses or hosted sessions. Stop on an unknown write outcome.
"""
from pathlib import Path
from decimal import Decimal
import json,subprocess,sys,re,hashlib,importlib.util
from urllib.parse import urlsplit
from playwright.sync_api import expect
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';D=['/usr/local/bin/docker','--context','desktop-linux']
old=W.parent/'lajur-koreksi-pembayaran73-des10';sys.path.insert(0,str(old/'tests/payment_correction73'))
spec=importlib.util.spec_from_file_location('retur74_actual_browser_transport',old/'tests/payment_correction73/browser_runtime.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
R=json.loads((Q/'HTTP74-INTEGRATED2-PRESENTATION.json').read_text());assert R['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'and R['workers_started']is False
fixture=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert fixture['container']==R['container']and fixture['operation']==R['operation'];CID=R['container']
seed=json.loads((Q/'INTEGRATED74-SOURCE-B-RESUME.json').read_text());assert seed['status']=='PASS_NATIVE_UNBILLED_SOURCE_JOURNEY_ONLY'and seed['current']is None
SOURCE=seed['ids']['shipment'];PRODUCT=seed['ids']['product'];B=seed['steps']['resume_identity']['company'];A='831c5c06-9595-4019-b496-bf1d363050a6';BASE='/penjualan/retur';ORIGIN=m.ORIGIN;U=m.U
OUT=Q/'browser/RETUR74-INTEGRATED2-PRESENTATION.json';assert not OUT.exists(),'Inspect current receipt; do not replay writes';OUT.parent.mkdir(exist_ok=True)
def allowed(path,method,scope_path=None):
 if method not in('GET','POST')or any(x in path for x in ['%','#','?']):return False
 if path in ['/login','/perusahaan']:return True
 if method=='POST':return path in ['/api/v1/sales/returns/preview','/api/v1/sales/returns/requests/status']
 return(path in ['/draf','/jurnal-manual','/penjualan',BASE,BASE+'/sumber']or bool(re.fullmatch('/static/lajur/assets/[A-Za-z0-9._-]+',path))or bool(re.fullmatch(BASE+'/(?:baru/'+U+'|dokumen/'+U+'(?:/(?:ubah|hapus|duplikat))?)',path))or bool(re.fullmatch('/api/v1/sales/returns/(?:bootstrap|documents|documents/'+U+'(?:/history)?|sources|sources/'+U+'|choices)',path)))
class ActualHTTP(m.ActualHTTP):
 def __init__(self,out,module='supplier71',runtime_receipt=None):
  import httpx
  self.rep=R;self.cid=CID;self.port=R['port'];self.out=out;self.path_guard=allowed;self.cookies=httpx.Cookies()
  meta=json.loads(subprocess.check_output(D+['inspect',CID]))[0];assert meta['Config']['Labels']['lajur.operation']==R['operation']and meta['State']['Running']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
  for n,pin in R['source_manifest'].items():
   p=W/'rebuild'/n if n.startswith('app/')else W/n if n.startswith('frontend/dist/')else W/'rebuild/start.py'if n=='start.py'else None
   if p is not None:assert hashlib.sha256(p.read_bytes()).hexdigest()==pin,'Runtime source drift: '+n
m.ActualHTTP=ActualHTTP;m.base.FOLDER=Q;m.base.ROOT=W;m.base.transport.allowed_fixture_path=lambda path,module='supplier71',method='GET':module=='supplier71'and allowed(path,method)
class Browser(m.Browser):
 def login(self):
  p=self.page;self.goto('/login');a=json.loads(subprocess.check_output(D+['exec',CID,'cat','/tmp/lajur-native68/runtime74/auth.private.json']))['web_logins'][self.who]
  p.get_by_label('Email',exact=True).fill(a['email']);p.get_by_label('Kata sandi',exact=True).fill(a['password'])
  with p.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/login')as response:p.get_by_role('button',name='Masuk ke Lajur',exact=True).click()
  assert response.value.status==303;p.wait_for_url(re.compile(re.escape(ORIGIN)+r'/(?:draf|jurnal-manual|perusahaan)(?:\?.*)?$'));self.goto('/perusahaan');p.get_by_label('Perusahaan',exact=True).select_option(B if self.who=='b'else A)
  with p.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/perusahaan')as response:p.get_by_role('button',name='Masuk ke perusahaan',exact=True).click()
  assert response.value.status==303;p.wait_for_url(re.compile(re.escape(ORIGIN)+r'/(?:draf|jurnal-manual|perusahaan)(?:\?.*)?$'));self.event('Normal login and company selection PASS')
def observe():
 code=r'''from pathlib import Path
import json,sys
sys.path.insert(0,'/tmp/qa-deps');import psycopg
p=json.load(sys.stdin);a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',user='lajur_pilot_b',password=a['db_passwords']['lajur_pilot_b'],dbname='postgres',sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
 c.execute('SET TRANSACTION READ ONLY');who=c.execute('SELECT session_user,current_user,k.perusahaan_id::text FROM lajur.konteks()k').fetchone();assert who==('lajur_pilot_b','lajur_pilot_b',p['company'])
 v=c.execute("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'drafts',(SELECT count(*)FROM lajur.draf),'balanced',NOT EXISTS(SELECT FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit)),'stock',(SELECT jsonb_build_array(sum(perubahan_jumlah)::text,sum(perubahan_nilai)::text)FROM lajur.peristiwa_stok WHERE produk_id=%s),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)x),'source_hash',(SELECT md5(to_jsonb(v)::text)FROM lajur.versi_pengiriman46 v WHERE id=%s))",(p['product'],p['version'])).fetchone()[0]
print(json.dumps(v))
'''
 return json.loads(subprocess.check_output(D+['exec','-i','-u','postgres',CID,'/usr/local/bin/python','-B','-c',code],input=json.dumps(dict(company=B,product=PRODUCT,version=seed['shipment_version'])).encode(),timeout=25))
r=dict(status='STARTED_ACTUAL_BROWSER_SALES74',operation=R['operation'],runtime_source_sha256=R['source_sha256'],full_ci=False,beta_touched=False,steps={},current=None)
def save():OUT.write_text(json.dumps(r,indent=2)+'\n')
def step(name,v):r['steps'][name]=v;r['current']=None;save()
def intent(name):r['current']=name;save()
def save_form(b,label):
 intent(label)
 with b.page.expect_response(lambda x:x.request.method=='POST'and urlsplit(x.url).path=='/api/v1/sales/returns/commands')as response:b.page.get_by_role('button',name={'create':'Simpan Retur','update':'Simpan Perubahan','delete':'Hapus Retur'}[label],exact=True).click()
 x=response.value;assert x.status==200,(label,x.status,x.text());ack=x.json();step(label,ack);b.page.wait_for_url(re.compile(re.escape(ORIGIN+BASE)+'/dokumen/'+U+'$'));expect(b.page.get_by_role('heading',name=ack['number'],exact=True)).to_be_visible();return ack
qa=json.loads((Q/'browser/RETUR74-INTEGRATED2-v3.json').read_text());assert qa['status']=='PASS_ACTUAL_BROWSER_SALES74_CROSS_DEVICE_LIFECYCLE';doc=qa['document_id'];before=observe();assert before==qa['steps']['after_delete'];save()
try:
 for width in [1366,390]:
  with Browser('RETUR74-INTEGRATED2-PRESENTATION-'+str(width),width,'b')as b:
   b.login();b.goto(BASE+'/dokumen/'+doc);expect(b.page.get_by_text('Jumlah pada dokumen terakhir',exact=True)).to_be_visible();expect(b.page.get_by_text('Nilai retur aktif',exact=True)).to_be_visible();expect(b.page.get_by_text(re.compile('Retur sudah dihapus dan nilai aktifnya nol'))).to_be_visible();b.page.screenshot(path=str(b.out/'deleted-detail.png'),full_page=True)
   b.goto(BASE+'/dokumen/'+doc+'/ubah');back=b.page.get_by_role('link',name='← Kembali ke detail',exact=True);expect(back).to_be_visible();back.click();expect(b.page.get_by_role('heading',name=qa['steps']['create']['number'],exact=True)).to_be_visible()
   b.goto(BASE+'/baru/'+SOURCE);b.page.get_by_role('textbox',name='Jumlah kembali (kg)',exact=True).fill('1');b.page.get_by_role('textbox',name='Alasan retur',exact=True).fill('Pemeriksaan tampilan tanpa Simpan');expect(b.page.get_by_role('button',name='Simpan Retur',exact=True)).to_be_enabled(timeout=30000)
   metrics=b.page.locator('textarea').evaluate('(n)=>{const s=getComputedStyle(n),p=getComputedStyle(n.parentElement);return {font:s.fontFamily,parentFont:p.fontFamily,paddingLeft:parseFloat(s.paddingLeft),borderRadius:parseFloat(s.borderRadius),documentWidth:document.documentElement.scrollWidth,viewport:innerWidth,labelDisplay:getComputedStyle(document.querySelector(".lajur-search-select label")).display}}')
   assert metrics['font']==metrics['parentFont']and metrics['paddingLeft']>=8 and metrics['borderRadius']>=4 and metrics['labelDisplay']=='block';assert metrics['documentWidth']<=metrics['viewport']+1
   b.page.screenshot(path=str(b.out/'form-preview.png'),full_page=True);assert observe()==before;assert not b.rep['page_errors']and not b.rep['external_requests'];b.rep['status']='PASS_PRESENTATION_DELTA_NO_FINANCIAL_COMMAND';b.rep['metrics']=metrics;b.save();step('width_'+str(width),metrics)
 r.update(status='PASS_ACTUAL_PRESENTATION_DELTA_DESKTOP_PHONE_READ_ONLY',current=None,financial_commands=0,before=before,after=observe(),limits=['Chromium only','Deleted detail and create preview; no lifecycle repeated','Hapus copy/date also covered by focused unit']);save();print(json.dumps({k:v for k,v in r.items()if k not in ['steps','before','after']}))
except BaseException as e:r.update(status='FAIL_STOP_PRESENTATION_READ_ONLY',error_type=type(e).__name__,error=str(e));save();raise

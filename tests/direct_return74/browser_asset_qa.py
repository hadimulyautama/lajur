"""Independent actual Chromium QA; owned fixture only, no mocked responses.
One create/update/delete sequence. Any uncertain outcome stops without retry.
"""
from pathlib import Path
import importlib.util,json,re,subprocess,sys,hashlib
from urllib.parse import urlsplit
from playwright.sync_api import expect
ROOT=Path(__file__).resolve().parents[2];Q=ROOT/'docs/qa/direct_return74';D=['/usr/local/bin/docker','--context','desktop-linux']
OLD=ROOT.parent/'lajur-koreksi-pembayaran73-des10'
sys.path.insert(0,str(OLD/'tests/payment_correction73'))
spec=importlib.util.spec_from_file_location('asset74_browser_transport',OLD/'tests/payment_correction73/browser_runtime.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
CID='98ab71f07b6de5eb535d529d32986904c5c25d748ec830f50088f8ddff94cffc';OP='c640414cdb5644d181fff65f13060b72';SOURCE='6aff64c8-c7c2-4238-8c3c-ff3659f0134d';A='831c5c06-9595-4019-b496-bf1d363050a6';B='e8a9c4cc-20cb-4bf4-b88d-1e5abed33884';U=m.U;ORIGIN=m.ORIGIN;BASE='/pembelian/penyelesaian';PRESENTATION='--presentation3-readonly'in sys.argv
def allowed(path,method,scope_path=None):
 if method not in('GET','POST')or any(x in path for x in ['%','#','?']):return False
 if path in ['/login','/perusahaan']:return True
 if method=='POST':return path in ['/api/v1/purchasing/settlements/preview','/api/v1/purchasing/settlements/commands']
 return (m.allowed(path,method,scope_path)or path in ['/aset-tetap',BASE+'/retur',BASE+'/sumber/return']or bool(re.fullmatch('/aset-tetap/'+U,path))or bool(re.fullmatch(BASE+'/(?:baru/return/'+U+'|dokumen/'+U+'(?:/(?:ubah|hapus))?)',path))or bool(re.fullmatch('/api/v1/purchasing/settlements/(?:bootstrap|sources|sources/'+U+'|choices|documents|documents/'+U+'(?:/history)?|requests/'+U+')',path)))
class ActualHTTP(m.ActualHTTP):
 def __init__(self,out,module='supplier71',runtime_receipt=None):
  import httpx
  self.rep=json.loads((Q/('HTTP74-RUNTIME-PRESENTATION3.json'if PRESENTATION else'HTTP74-RUNTIME-RESUME2.json')).read_text());assert self.rep['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'and self.rep['container']==CID and self.rep['operation']==OP and self.rep['workers_started']is False
  if PRESENTATION:assert self.rep['source_sha256']=='352cea4169b35ffc47ad0fd4ee3076153d0207df1e40c592a567f1ab65f48c32'
  self.cid=CID;self.port=self.rep['port'];self.out=out;self.path_guard=allowed;self.cookies=httpx.Cookies()
  meta=json.loads(subprocess.check_output(D+['inspect',CID]))[0];assert meta['State']['Running']and meta['Config']['Labels']['lajur.operation']==OP and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
  for n,pin in self.rep['source_manifest'].items():
   p=ROOT/'rebuild'/n if n.startswith('app/')else ROOT/n if n.startswith('frontend/dist/')else ROOT/'rebuild/start.py'if n=='start.py'else None
   if p is not None:assert hashlib.sha256(p.read_bytes()).hexdigest()==pin,'Runtime source changed: '+n
m.ActualHTTP=ActualHTTP;m.base.FOLDER=Q;m.base.transport.allowed_fixture_path=lambda path,module='supplier71',method='GET':module=='supplier71'and allowed(path,method)
class Browser(m.Browser):
 def login(self):
  p=self.page;self.goto('/login');auth=json.loads(subprocess.check_output(D+['exec',CID,'cat','/tmp/lajur-native68/runtime74/auth.private.json']))['web_logins'][self.who]
  p.get_by_label('Email',exact=True).fill(auth['email']);p.get_by_label('Kata sandi',exact=True).fill(auth['password'])
  with p.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/login')as response:p.get_by_role('button',name='Masuk ke Lajur',exact=True).click()
  assert response.value.status==303;p.wait_for_url(re.compile(re.escape(ORIGIN)+r'/(?:draf|jurnal-manual|perusahaan)(?:\?.*)?$'));self.goto('/perusahaan');p.get_by_label('Perusahaan',exact=True).select_option(A if self.who=='a'else B)
  with p.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/perusahaan')as response:p.get_by_role('button',name='Masuk ke perusahaan',exact=True).click()
  assert response.value.status==303;p.wait_for_url(re.compile(re.escape(ORIGIN)+r'/(?:draf|jurnal-manual|perusahaan)(?:\?.*)?$'));self.event('Normal fixture login/company PASS')
def observe():
 code=r'''import json,sys
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from pathlib import Path
from psycopg.types.json import Jsonb
a=json.loads(Path('/tmp/lajur-native68/runtime74/auth.private.json').read_text());out={}
for role in ['lajur_pilot_a','lajur_pilot_b']:
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
  c.execute('SET TRANSACTION READ ONLY');who=c.execute('SELECT session_user,current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k').fetchone();assert who[0]==who[1]==role and who[3]is True;t=who[2]
  journals=c.execute("SELECT id::text,md5(to_jsonb(j)::text)FROM lajur.jurnal j ORDER BY id").fetchall()
  ledger=c.execute("SELECT akun,sum(debit)::text,sum(kredit)::text FROM lajur.baris_jurnal GROUP BY akun ORDER BY akun").fetchall()
  stock=c.execute("SELECT count(*),md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.dokumen_fisik_stok x").fetchone()
  assets=c.execute('SELECT aset_id::text,retur_id::text,biaya_perolehan,akumulasi_dilepas,nilai_buku_dilepas FROM lajur.retur_aset_efektif74 ORDER BY aset_id').fetchall()
  q=dict(company_id=t,id='6aff64c8-c7c2-4238-8c3c-ff3659f0134d',document_kind='return',account_kind=None,selected=None,q='',page=1,per_page=20,as_of=None)
  try:
   with c.transaction():src=c.execute('SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(q))).fetchone()[0]
  except psycopg.Error as e:
   assert role=='lajur_pilot_b'and e.sqlstate=='P0002';src=dict(denied=e.sqlstate)
  out[role]=dict(company=t,tls=True,journals=journals,ledger=ledger,stock=stock,disposed=assets,source=src)
print(json.dumps(out,default=str))'''
 x=subprocess.run(D+['exec','-i',CID,'/usr/local/bin/python','-B','-c',code],text=True,capture_output=True,timeout=35)
 if x.returncode:raise RuntimeError('Readonly financial observation failed: '+x.stderr[-800:])
 return json.loads(x.stdout)
FOLLOW='--read-only-followup'in sys.argv
OUT=Q/'browser'/'ASSET74-INDEPENDENT.json';assert OUT.exists()==(FOLLOW or PRESENTATION),'Do not rerun uncertain/finished QA';OUT.parent.mkdir(parents=True,exist_ok=True)
R=json.loads(OUT.read_text())if FOLLOW or PRESENTATION else dict(status='INTENT_ACTUAL_BROWSER_ASSET74',cases=[],full_ci=False,beta_touched=False,limits=['Chromium only; Safari/WebKit not tested','Owned fixture, not hosted Beta'])
def save():OUT.write_text(json.dumps(R,indent=2,ensure_ascii=False)+'\n')
def calls(b):return[json.loads(x)for x in (b.out/'rpc.jsonl').read_text().splitlines()]if(b.out/'rpc.jsonl').exists()else[]
def artifact(b,label):
 b.page.screenshot(path=str(b.out/(label+'.png')),full_page=True);(b.out/(label+'.txt')).write_text(b.page.locator('main').inner_text());g=b.page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');assert g['scroll']<=g['width']+1;return g
def fill_new(b,reference):
 p=b.page;expect(p.get_by_role('heading',name='Buat retur',exact=True)).to_be_visible();p.get_by_role('combobox',name='Akun kredit pemasok',exact=False).click();option=p.get_by_role('option').filter(has_text='1400');expect(option).to_have_count(1);option.click();p.get_by_label('Bukti retur / kredit pemasok',exact=True).fill(reference);p.get_by_label('Unit dan kredit penuh sesuai dokumen pemasok',exact=True).check();p.get_by_role('checkbox',name=re.compile('^Kembalikan unit 1 ')).check();expect(p.get_by_role('button',name='Simpan retur',exact=True)).to_be_enabled(timeout=30000)
 pv=next(x for x in reversed(calls(b))if x['method']=='POST'and x['path'].endswith('/preview')and x['phase']=='HTTP_OBSERVED');assert pv['status']==200 and pv['response']['effect_kind']=='asset';return pv
def apply_ui(b,button,action):
 previous=len([x for x in calls(b)if x['path'].endswith('/commands')and x['phase']=='BEFORE_ONE_HTTP']);R['pending']=dict(case=b.out.name,action=action,previous_commands=previous);save()
 with b.page.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path.endswith('/settlements/commands'),timeout=30000)as response:b.page.get_by_role('button',name=button,exact=True).click()
 assert response.value.status in(200,201),response.value.status;ack=response.value.json();R['last_ack']=ack;save();b.page.wait_for_url(re.compile(re.escape(ORIGIN+BASE+'/dokumen/'+ack['document_id'])+'$'));expect(b.page.get_by_role('heading',name='Riwayat perubahan',exact=True)).to_be_visible()
 records=[x for x in calls(b)if x['path'].endswith('/commands')and x['phase']=='HTTP_OBSERVED'];assert len(records)==previous+1;record=records[-1];assert record['request_body']['action']==action and record['response']==ack;R['cases'].append(dict(action=action,request=record['request_body'],ack=ack));R.pop('pending',None);save();return ack
if PRESENTATION:
 assert not FOLLOW and R['status']=='PASS_ACTUAL_CHROMIUM_390_1366_ASSET_RETURN_CREATE_UPDATE_DELETE'
 F=Q/'browser'/'ASSET74-PRESENTATION3-P2-READONLY.json';assert not F.exists()
 result=dict(status='INTENT_READONLY_TWO_P2_PRESENTATION3',source_sha256='352cea4169b35ffc47ad0fd4ee3076153d0207df1e40c592a567f1ab65f48c32',cases=[],full_ci=False,beta_touched=False,financial_commands=0)
 def fs():F.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
 fs()
 try:
  before=observe();assert before==R['after'];result['before']=before;fs();stop=json.loads((Q/'ASSET74-STOP-SYSTEM1.json').read_text());asset=stop['asset']
  for width in[390,1366]:
   with Browser('ASSET74-PRESENTATION3-P2-'+str(width),width)as b:
    p=b.page;b.login();b.goto(BASE+'/sumber/return');expect(p.get_by_role('heading',name='Pilih tagihan untuk retur',exact=True)).to_be_visible();expect(p.get_by_text('Pilih tagihan langsung, tagihan dari penerimaan, atau tagihan aset yang masih memenuhi syarat retur.',exact=True)).to_be_visible();assert 'Retur dari tagihan langsung belum termasuk'not in p.locator('main').inner_text();result['cases'].append(dict(width=width,name='source_copy_all_three_kinds',geometry=artifact(b,'source-copy')));fs()
    b.goto(BASE+'/retur');expect(p.get_by_text('Retur barang atau unit aset menghasilkan kredit pemasok; pembayaran asal tetap.',exact=True)).to_be_visible();result['cases'].append(dict(width=width,name='return_list_asset_copy',geometry=artifact(b,'return-list-copy')));fs()
    b.goto('/aset-tetap/'+asset);expect(p.get_by_text('Diretur',exact=True).first).to_be_visible();expect(p.get_by_text('Dihentikan permanen',exact=True).first).to_be_visible();text=p.locator('main').inner_text();assert 'Metadata otomasi penyusutan belum tersedia'not in text and 'Status otomasi belum tersedia'not in text;result['cases'].append(dict(width=width,name='disposed_asset_automation_stopped',geometry=artifact(b,'automation-stopped')));fs();assert not any(x['method']=='POST'and x['path'].startswith('/api/v1/')for x in calls(b));b.rep['status']='PASS_TWO_P2_READONLY_PRESENTATION3';b.save()
   rep=json.loads((b.out/'receipt.json').read_text());assert all(not rep[k]for k in['page_errors','proxy_errors','external_requests','blocked_requests','websockets'])and rep['all_owned_browser_resources_closed']
  result['after']=observe();assert result['before']==result['after'];result['status']='PASS_TWO_P2_390_1366_PRESENTATION3_READONLY_NO_FINANCIAL_DELTA';fs();print(result['status']);sys.exit(0)
 except BaseException as e:
  if isinstance(e,SystemExit)and e.code==0:raise
  result.update(status='FAIL_STOP_P2_PRESENTATION3_READONLY',error_type=type(e).__name__,error=str(e)[:1600]);fs();raise
if FOLLOW:
 assert R['status']=='PASS_ACTUAL_CHROMIUM_390_1366_ASSET_RETURN_CREATE_UPDATE_DELETE'and'followup'not in R
 F=Q/'browser'/'ASSET74-READONLY-FOLLOWUP.json';assert not F.exists()
 result=dict(status='INTENT_READONLY_DETAILS_TWO_TENANTS',cases=[],full_ci=False,beta_touched=False)
 def fs():F.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
 fs()
 try:
  before=observe();assert before==R['after'];result['before']=before;fs();doc=R['last_ack']['document_id'];stop=json.loads((Q/'ASSET74-STOP-SYSTEM1.json').read_text());stopdoc=stop['ids']['return_doc'];asset=stop['asset']
  with Browser('ASSET74-DETAILS-390',390)as b:
   p=b.page;b.login();b.goto(BASE+'/dokumen/'+doc);expect(p.get_by_role('heading',name='Riwayat perubahan',exact=True)).to_be_visible();expect(p.get_by_text('Dihapus',exact=True).first).to_be_visible();result['cases'].append(dict(name='mobile_deleted_detail',geometry=artifact(b,'deleted')));fs()
   b.goto(BASE+'/dokumen/'+stopdoc);expect(p.get_by_role('heading',name='Riwayat perubahan',exact=True)).to_be_visible();assert p.get_by_role('link',name='Ubah',exact=True).count()==0 and p.get_by_role('link',name='Hapus',exact=True).count()==0;expect(p.get_by_text(re.compile('pemulihan otomatis')).first).to_be_visible();result['cases'].append(dict(name='mobile_stopped_return_detail_held',geometry=artifact(b,'stopped')));fs()
   b.goto('/aset-tetap/'+asset);expect(p.get_by_text('Diretur',exact=True).first).to_be_visible();expect(p.get_by_text('Aset telah diretur',exact=False).first).to_be_visible();result['cases'].append(dict(name='mobile_disposed_register_detail',geometry=artifact(b,'asset-detail')));fs();assert not any(x['method']=='POST'and x['path'].startswith('/api/v1/')for x in calls(b));b.rep['status']='PASS_READONLY_MOBILE_DETAILS_REGISTER';b.save()
  with Browser('ASSET74-TENANT-B-390',390,who='b')as b:
   p=b.page;b.login();b.goto(BASE+'/baru/return/'+SOURCE);expect(p.get_by_role('alert').first).to_be_visible();events=calls(b);foreign=next(x for x in reversed(events)if'/sources/'+SOURCE in x['path']and x['phase']=='HTTP_OBSERVED');assert foreign['status']in(403,404);result['cases'].append(dict(name='foreign_source_denied_browser',http_status=foreign['status'],geometry=artifact(b,'denied')));fs();assert not any(x['method']=='POST'and x['path'].startswith('/api/v1/')for x in events);b.rep['status']='PASS_FOREIGN_SOURCE_BROWSER_DENIAL';b.save()
  result['after']=observe();assert result['before']==result['after'];result['status']='PASS_READONLY_MOBILE_DETAIL_REGISTER_TWO_TENANTS';fs();print(result['status']);sys.exit(0)
 except BaseException as e:
  if isinstance(e,SystemExit)and e.code==0:raise
  result.update(status='FAIL_STOP_READONLY_FOLLOWUP',error_type=type(e).__name__,error=str(e)[:1600]);fs();raise
try:
 R['before']=observe();save();before=R['before'];assert before['lajur_pilot_a']['source']['available_minor']=='11200000000'and len(before['lajur_pilot_a']['source']['items'])==2
 for width in[390,1366]:
  with Browser('ASSET74-CANCEL-'+str(width),width)as b:
   b.login();b.goto(BASE+'/baru/return/'+SOURCE);pv=fill_new(b,'Bukti uji Batal '+str(width));R['cases'].append(dict(width=width,phase='preview_cancel',preview=pv,geometry=artifact(b,'preview')));save();b.page.on('dialog',lambda d:d.accept());b.page.get_by_role('button',name='Batal',exact=True).click();b.page.wait_for_url(re.compile(re.escape(ORIGIN+BASE+'/sumber/return')+'$'));assert not any(x['path'].endswith('/commands')for x in calls(b));assert observe()==before;b.rep['status']='PASS_PREVIEW_CANCEL_NO_WRITE';b.save()
 with Browser('ASSET74-LIFECYCLE-1366',1366)as b:
  p=b.page;b.login();b.goto(BASE+'/baru/return/'+SOURCE);pv=fill_new(b,'Bukti retur browser aset');assert len(pv['request_body']['input']['items'])==1;artifact(b,'create-preview');ack=apply_ui(b,'Simpan retur','create');doc=ack['document_id'];R['after_create']=observe();save();assert len(R['after_create']['lajur_pilot_a']['journals'])==len(before['lajur_pilot_a']['journals'])+1;artifact(b,'created')
  p.get_by_role('link',name='Ubah',exact=True).click();expect(p.get_by_role('heading',name='Ubah retur',exact=True)).to_be_visible();p.get_by_label('Bukti retur / kredit pemasok',exact=True).fill('Bukti retur browser diperbaiki');p.get_by_label('Alasan perubahan',exact=True).fill('Perbaikan referensi sintetis');expect(p.get_by_role('button',name='Simpan retur',exact=True)).to_be_enabled(timeout=30000);artifact(b,'update-preview');apply_ui(b,'Simpan retur','update');artifact(b,'updated')
  p.get_by_role('link',name='Hapus',exact=True).click();p.get_by_label('Alasan hapus',exact=True).fill('Pembatalan dokumen uji sintetis');expect(p.get_by_role('button',name='Hapus retur',exact=True)).to_be_enabled(timeout=30000);artifact(b,'delete-preview');apply_ui(b,'Hapus retur','delete');expect(p.get_by_text('Dihapus',exact=True).first).to_be_visible();artifact(b,'deleted');b.goto('/aset-tetap');expect(p.get_by_role('heading',name='Aset Tetap',exact=True)).to_be_visible();artifact(b,'register');b.rep['status']='PASS_CREATE_UPDATE_DELETE_ACTUAL_UI';b.save()
 R['after']=observe();save();after=R['after'];a=after['lajur_pilot_a'];old=before['lajur_pilot_a'];assert len(a['journals'])==len(old['journals'])+4 and all(row in a['journals']for row in old['journals']);assert a['stock']==old['stock']and a['source']==old['source']and a['disposed']==old['disposed'];net=lambda rows:{code:int(dr)-int(cr)for code,dr,cr in rows};assert net(a['ledger'])==net(old['ledger']);assert after['lajur_pilot_b']==before['lajur_pilot_b']
 R['status']='PASS_ACTUAL_CHROMIUM_390_1366_ASSET_RETURN_CREATE_UPDATE_DELETE';save();print(R['status'])
except BaseException as e:
 R.update(status='FAIL_STOP_RECONCILE_ACTUAL_ASSET_BROWSER',error_type=type(e).__name__,error=str(e)[:1600]);save()
 try:R['observed_after_failure']=observe();save()
 except BaseException as x:R['readback_error']=str(x)[:1000];save()
 raise

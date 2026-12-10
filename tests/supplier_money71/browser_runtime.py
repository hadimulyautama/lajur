"""Actual browser→closed HTTPS proxy→normal FastAPI→signed Rust→PostgreSQL.
No mocked business/authentication responses, role switching, POST retry or
hosted account is used. Generated synthetic credentials stay in memory.
"""
import json,os,sys,subprocess,hashlib,base64,io,time,re
from pathlib import Path
from contextlib import ExitStack
from urllib.parse import urlsplit
import httpx
from playwright.sync_api import sync_playwright
from native_client import ROOT,DOCKER
from scope71 import allowed
import strict_origin71 as transport
ORIGIN='https://kas-bank-fixture.up.railway.app'
FOLDER=ROOT/'docs/qa/paket-pemasok-lot71'
class ActualHTTP:
 def __init__(self,out,module='supplier71',runtime_receipt=None):
  assert module in('supplier71','lot72')
  filename=runtime_receipt or('HTTP-RUNTIME-LOT72-START.json'if module=='lot72'else'HTTP-RUNTIME-START.json');assert filename in('HTTP-RUNTIME-START.json','HTTP-RUNTIME-LOT72-START.json')
  from scope72 import allowed as lot_allowed
  self.path_guard=lot_allowed if module=='lot72'else allowed
  self.rep=json.loads((FOLDER/filename).read_text());assert self.rep['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING';self.cid=self.rep['container'];self.port=self.rep['port'];self.out=out;self.cookies=httpx.Cookies()
  assert self.cid=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
  meta=json.loads(subprocess.check_output(DOCKER+['inspect',self.cid]))[0];assert meta['State']['Running']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
  for name,pin in self.rep['source_manifest'].items():
   p=ROOT/'rebuild'/name if name.startswith('app/')else ROOT/name if name.startswith('frontend/dist/')else ROOT/'rebuild/start.py'if name=='start.py'else None
   if p is not None:assert hashlib.sha256(p.read_bytes()).hexdigest()==pin,'Runtime source changed: '+name
 def request(self,method,path,*,headers=None,content=b'',follow_redirects=False,**kw):
  assert not follow_redirects and not kw and self.path_guard(urlsplit(path).path,method)
  hs={k.lower():v for k,v in dict(headers or{}).items()};assert hs.get('host')=='kas-bank-fixture.up.railway.app'
  for k in ['content-length','connection','accept-encoding']:hs.pop(k,None)
  hs['x-forwarded-proto']='https';raw=content.encode()if isinstance(content,str)else content
  record=dict(method=method,path=path,phase='BEFORE_ONE_HTTP',time=time.time())
  if method=='POST'and path.startswith('/api/v1/'):record['request_body']=json.loads(raw)
  with self.out.open('a')as f:f.write(json.dumps(record)+'\n')
  payload=dict(method=method,path=path,headers=hs,body=base64.b64encode(raw).decode(),port=self.port)
  code="""import sys,json,base64,http.client
p=json.loads(sys.stdin.read());c=http.client.HTTPConnection('127.0.0.1',p['port'],timeout=20)
try:
 c.request(p['method'],p['path'],body=base64.b64decode(p['body']),headers=p['headers']);r=c.getresponse();b=r.read(2097153);assert len(b)<=2097152
 print(json.dumps(dict(status=r.status,headers=[(k,v)for k,v in r.getheaders()if k.lower()not in['content-length','transfer-encoding','connection']],body=base64.b64encode(b).decode())))
finally:c.close()
"""
  x=subprocess.run(DOCKER+['exec','-i',self.cid,'/usr/local/bin/python','-B','-c',code],input=json.dumps(payload).encode(),capture_output=True,timeout=25)
  if x.returncode:raise RuntimeError('Unknown real HTTP outcome; inspect the receipt before any retry')
  obj=json.loads(x.stdout);record.update(phase='HTTP_OBSERVED',status=obj['status'])
  if method=='POST'and path.startswith('/api/v1/'):record['response']=json.loads(base64.b64decode(obj['body']))
  with self.out.open('a')as f:f.write(json.dumps(record)+'\n')
  return httpx.Response(obj['status'],headers=obj['headers'],content=base64.b64decode(obj['body']),request=httpx.Request(method,ORIGIN+path))
class Browser:
 def __init__(self,name,width=1366,who='a',module='supplier71',runtime_receipt=None):
  self.out=FOLDER/'browser'/name;assert not self.out.exists(),'Read existing browser receipt; never repeat uncertain transactions';self.out.mkdir(mode=0o700,parents=True)
  assert module in('supplier71','lot72');self.module=module;self.runtime_receipt=runtime_receipt
  self.rep=dict(status='STARTED',width=width,who=who,module=module,events=[],http=[],browser_requests=[],connects=[],proxy_errors=[],page_errors=[],external_requests=[],websockets=[],blocked_requests=[],intents=[]);self.width=width;self.who=who;self.stack=ExitStack();self.save()
 def save(self):(self.out/'receipt.json').write_text(json.dumps(self.rep,indent=2,default=str)+'\n')
 def event(self,name,**kw):self.rep['events'].append(dict(name=name,**kw));self.save();print(name,flush=True)
 def __enter__(self):
  tmp=self.out/'tmp';tmp.mkdir(mode=0o700);os.environ['RUNNER_TEMP']=str(tmp)
  try:
   self.rpc=ActualHTTP(self.out/'rpc.jsonl',self.module,self.runtime_receipt);self.proxy=self.stack.enter_context(transport.StrictOriginProxy(self.rpc,self.rep,module=self.module));self.proxy.phase='bootstrap-no-context'
   self.pw=sync_playwright().start();self.stack.callback(self.pw.stop)
   self.browser=self.pw.chromium.launch(headless=True,proxy=dict(server=self.proxy.url,bypass='<-loopback>'),args=['--disable-quic','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']);self.stack.callback(self.browser.close);self.proxy.phase='application-context';self.proxy.case=dict(width=self.width,who=self.who)
   self.context=self.browser.new_context(viewport=dict(width=self.width,height=900 if self.width>760 else 844),locale='id-ID',ignore_https_errors=True,service_workers='block',proxy=dict(server=self.proxy.url,bypass='<-loopback>'));self.stack.callback(self.context.close)
   def guard(route):
    u=urlsplit(route.request.url)
    if u.scheme+'://'+u.netloc!=ORIGIN or not self.rpc.path_guard(u.path,route.request.method):self.rep['blocked_requests'].append(dict(path=u.path,method=route.request.method));route.abort()
    else:route.continue_()
   self.context.route('**/*',guard);self.page=self.context.new_page();self.page.set_default_timeout(30000);self.page.on('pageerror',lambda e:self.rep['page_errors'].append(str(e)));return self
  except BaseException:self.stack.close();raise
 def goto(self,path):
  r=self.page.goto(ORIGIN+path);assert r.status==200,(path,r.status);return r
 def login(self):
  p=self.page;self.goto('/login');raw=subprocess.check_output(DOCKER+['exec',self.rpc.cid,'cat','/tmp/lajur-native68/runtime71/auth.private.json']);a=json.loads(raw)['web_logins'][self.who]
  p.get_by_label('Email',exact=True).fill(a['email']);p.get_by_label('Kata sandi',exact=True).fill(a['password'])
  with p.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/login')as response:p.get_by_role('button',name='Masuk ke Lajur',exact=True).click()
  assert response.value.status==303; p.wait_for_url(re.compile(re.escape(ORIGIN)+r'/(?:draf|jurnal-manual|perusahaan)(?:\?.*)?$'));self.goto('/perusahaan')
  tenant={'a':'831c5c06-9595-4019-b496-bf1d363050a6','b':'e8a9c4cc-20cb-4bf4-b88d-1e5abed33884'}[self.who];p.get_by_label('Perusahaan',exact=True).select_option(tenant)
  with p.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/perusahaan')as response:p.get_by_role('button',name='Masuk ke perusahaan',exact=True).click()
  assert response.value.status==303;p.wait_for_url(re.compile(re.escape(ORIGIN)+r'/(?:draf|jurnal-manual|perusahaan)(?:\?.*)?$'));self.event('Normal login and company selection PASS')
 def __exit__(self,kind,value,tb):
  if kind:
   self.rep.update(status='FAIL_STOP_RECONCILE',error_type=kind.__name__,error=str(value)[:1500],url=self.page.url)
   try:self.page.screenshot(path=str(self.out/'failure.png'),full_page=True)
   except Exception:pass
  self.stack.close();self.rep['all_owned_browser_resources_closed']=True;self.save()

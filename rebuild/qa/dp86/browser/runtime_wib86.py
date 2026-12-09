"""Closed-origin independent browser QA; never starts application/DB services."""
from pathlib import Path
import base64, hashlib, json, os, re, subprocess, sys, time
from contextlib import ExitStack
from urllib.parse import urlsplit
import httpx
from playwright.sync_api import sync_playwright, expect

W=Path(__file__).resolve().parents[4]
OUT=W/'docs/qa/dp-pembelian86/browser-wib-final'
OLD=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime/pembelian85/ui85')
sys.path.insert(0,str(OLD))
import strict_origin85 as transport
D=['/usr/local/bin/docker','--context','desktop-linux']
CID='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
ORIGIN=transport.ORIGIN
PREFIX='/pembelian/penyelesaian'
API='/api/v1/purchasing/advances'
U=r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'

def need(value,message):
 if not value:raise AssertionError(message)

def allowed(path,method):
 if method not in ('GET','POST') or not path.startswith('/') or any(x in path for x in ['%','#','?']):return False
 if path in ['/login','/perusahaan']:return True
 if method=='GET':
  return path in ['/draf','/jurnal-manual','/favicon.ico','/api/v1/purchasing/settlements/bootstrap'] or bool(re.fullmatch(r'/static/lajur/assets/[A-Za-z0-9_.-]+\.(?:js|css)',path)) or bool(re.fullmatch(PREFIX+r'/dp/(?:pesanan/'+U+r'(?:/baru/(?:advance|allocation))?|dokumen/'+U+r'(?:/(?:ubah|hapus))?)',path)) or bool(re.fullmatch(API+r'/(?:bootstrap|choices|orders/'+U+r'(?:/(?:documents|invoices))?|documents/'+U+r'(?:/history)?|invoices/'+U+r'|requests/'+U+r')',path))
 return path in [API+'/preview',API+'/commands',API+'/cancel-request']

# Adapt the reviewed proxy's path gate, not its CONNECT authority or routing.
# Every nonfixture authority remains blocked without DNS/forwarding.
transport.allowed_fixture_path=lambda path,module='receiving68',method='GET':allowed(path,method)

class ActualRPC:
 def __init__(self,report):
  self.report=report;self.cookies=httpx.Cookies()
  self.runtime=json.loads((W/'docs/qa/dp-pembelian86/RUNTIME70-START6.json').read_text())
  need(self.runtime['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING','Root startup receipt not PASS')
  self.report['runtime']={k:self.runtime.get(k)for k in ['status','container','port','database','source_fingerprint','binary_sha256']}
  self.report['runtime']['registry_sha256']='611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f'
  self.report['runtime']['checkout_head']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=W,text=True).strip()
  need(self.runtime['container']==CID,'Unexpected fixture container');self.cid=CID;self.port=self.runtime['port']
  meta=json.loads(subprocess.check_output(D+['inspect',CID]))[0]
  need(meta['State']['Running'] and meta['HostConfig']['NetworkMode']=='none' and not meta['HostConfig']['PortBindings'],'Fixture network isolation mismatch')
  for name,pin in self.runtime['source_manifest'].items():
   source=W/'rebuild'/name if name.startswith('app/') or name=='start.py' else W/name if name.startswith('frontend/dist/') else None
   if source:need(hashlib.sha256(source.read_bytes()).hexdigest()==pin,'Source changed after runtime copy: '+name)
 def request(self,method,path,*,headers=None,content=b'',follow_redirects=False,**kwargs):
  need(not follow_redirects and not kwargs and allowed(urlsplit(path).path,method),'Request outside authorized fixture paths')
  hs={k.lower():v for k,v in dict(headers or {}).items()};need(hs.get('host')==transport.HOST,'Unexpected host')
  for k in ['content-length','connection','accept-encoding']:hs.pop(k,None)
  hs['x-forwarded-proto']='https';raw=content.encode() if isinstance(content,str) else content
  event=dict(method=method,path=path,phase='BEFORE_ONE_HTTP',at=time.time())
  if method=='POST' and path.startswith(API):event['input']=json.loads(raw)
  self.report['rpc'].append(event);self.flush()
  payload=dict(method=method,path=path,headers=hs,body=base64.b64encode(raw).decode(),port=self.port)
  code="""import sys,json,base64,http.client
p=json.load(sys.stdin);c=http.client.HTTPConnection('127.0.0.1',p['port'],timeout=20)
try:
 c.request(p['method'],p['path'],body=base64.b64decode(p['body']),headers=p['headers']);r=c.getresponse();raw=r.read(2097153);assert len(raw)<=2097152
 print(json.dumps(dict(status=r.status,headers=[(k,v)for k,v in r.getheaders()if k.lower()not in ['content-length','transfer-encoding','connection']],body=base64.b64encode(raw).decode())))
finally:c.close()
"""
  result=subprocess.run(D+['exec','-i',CID,'python','-B','-c',code],input=json.dumps(payload).encode(),capture_output=True,timeout=25)
  need(result.returncode==0,'Uncertain HTTP result: reconcile receipt before repeating')
  obj=json.loads(result.stdout);event.update(phase='HTTP_OBSERVED',status=obj['status'])
  body=base64.b64decode(obj['body'])
  if path.startswith(API):
   try:
    decoded=json.loads(body)
    event['result']={k:v for k,v in decoded.items()if k not in ['csrf_token']}if isinstance(decoded,dict)else decoded
   except ValueError:event['result']='NON_JSON'
  self.flush()
  return httpx.Response(obj['status'],headers=obj['headers'],content=body,request=httpx.Request(method,ORIGIN+path))
 def flush(self):(self.report['_out']/'receipt.json').write_text(json.dumps({k:v for k,v in self.report.items()if not k.startswith('_')},indent=2,default=str))

class Runtime:
 def __init__(self,name,width=1366,who='a'):
  self.out=OUT/(name+'-'+os.environ.get('QA86_ATTEMPT','1'));need(not self.out.exists(),'Existing QA receipt must be reconciled before any repeat');self.out.mkdir(mode=0o700)
  self.rep=dict(status='STARTED',width=width,who=who,rpc=[],events=[],http=[],browser_requests=[],connects=[],proxy_errors=[],page_errors=[],external_requests=[],websockets=[],blocked_requests=[],_out=self.out)
  self.width=width;self.who=who;self.stack=ExitStack()
 def event(self,name,**v):self.rep['events'].append(dict(name=name,**v));self.rpc.flush();print(name,flush=True)
 def __enter__(self):
  self.rpc=ActualRPC(self.rep);self.rpc.flush()
  tmp=OUT/'private-tmp';tmp.mkdir(mode=0o700,exist_ok=True);os.environ['RUNNER_TEMP']=str(tmp)
  self.proxy=self.stack.enter_context(transport.StrictOriginProxy(self.rpc,self.rep,module='receiving68'))
  try:
   pw=sync_playwright().start();self.stack.callback(pw.stop);self.proxy.phase='bootstrap-no-context'
   browser=pw.chromium.launch(headless=True,proxy=dict(server=self.proxy.url,bypass='<-loopback>'),args=['--disable-quic','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
   self.stack.callback(browser.close);self.rep['browser_version']=browser.version;self.proxy.phase='application-context';self.proxy.case=dict(width=self.width,who=self.who)
   self.context=browser.new_context(viewport=dict(width=self.width,height=900 if self.width>760 else 844),locale='id-ID',ignore_https_errors=True,service_workers='block',proxy=dict(server=self.proxy.url,bypass='<-loopback>'));self.stack.callback(self.context.close)
   def guard(route):
    u=urlsplit(route.request.url)
    if u.scheme+'://'+u.netloc!=ORIGIN or not allowed(u.path,route.request.method):self.rep['blocked_requests'].append(dict(path=u.path,method=route.request.method));route.abort()
    else:route.continue_()
   self.context.route('**/*',guard);transport.observe_requests(self.context,self.rep,self.width,'default')
   self.page=self.context.new_page();self.page.set_default_timeout(30000);self.page.on('pageerror',lambda e:self.rep['page_errors'].append(str(e)))
   return self
  except BaseException:self.stack.close();raise
 def goto(self,path):
  result=self.page.goto(ORIGIN+path);need(result.status==200,'GET fixture page failed '+str(result.status));return result
 def login(self):
  self.goto('/login');auth=json.loads(subprocess.check_output(D+['exec',CID,'cat','/tmp/lajur-native68/runtime/auth.private.json']))['web_logins'][self.who]
  self.page.get_by_label('Email',exact=True).fill(auth['email']);self.page.get_by_label('Kata sandi',exact=True).fill(auth['password'])
  with self.page.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/login')as rr:self.page.get_by_role('button',name='Masuk ke Lajur',exact=True).click()
  need(rr.value.status==303,'Normal synthetic login failed');self.page.wait_for_url(re.compile(re.escape(ORIGIN)+r'/(?:draf|jurnal-manual)$'))
  self.goto('/perusahaan');tenant={'a':'831c5c06-9595-4019-b496-bf1d363050a6','b':'e8a9c4cc-20cb-4bf4-b88d-1e5abed33884'}[self.who]
  self.page.get_by_label('Perusahaan',exact=True).select_option(tenant)
  with self.page.expect_response(lambda r:r.request.method=='POST'and urlsplit(r.url).path=='/perusahaan')as rr:self.page.get_by_role('button',name='Masuk ke perusahaan',exact=True).click()
  need(rr.value.status==303,'Company selection failed');self.page.wait_for_url(re.compile(re.escape(ORIGIN)+r'/(?:draf|jurnal-manual)$'));self.event('NORMAL_LOGIN_AND_COMPANY_PASS')
 def screenshot(self,name):
  self.page.screenshot(path=str(self.out/(name+'.png')),full_page=True)
  size=self.page.evaluate('({viewport:innerWidth,page:document.documentElement.scrollWidth})');need(size['page']<=size['viewport'],'Horizontal viewport overflow '+str(size));self.event('LAYOUT_CAPTURE',capture=name,size=size)
 def __exit__(self,kind,value,tb):
  if kind:
   self.rep.update(status='FAIL_STOP_RECONCILE',error_type=kind.__name__,error=str(value)[:1500],url=self.page.url)
   try:self.page.screenshot(path=str(self.out/'failure.png'),full_page=True)
   except Exception:pass
  self.stack.close();self.rep['all_owned_browser_resources_closed']=True;self.rpc.flush()

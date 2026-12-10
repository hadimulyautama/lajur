"""Reuse the sealed supplier71 synthetic HTTPS transport and actual app routing.
Only the synthetic native direct-invoice GET is added to the closed allowlist.
No authenticated user browser/session or hosted service is controlled here.
"""
from pathlib import Path
import hashlib,json,re,subprocess,sys
ROOT=Path(__file__).resolve().parents[2];OLD=ROOT.parent/'lajur-pemasok-lot-des9';F=ROOT/'docs/qa/payment_correction73';D=['/usr/local/bin/docker','--context','desktop-linux']
sys.path.insert(0,str(OLD/'tests/supplier_money71'))
# Load old helpers by their exact path under a unique module name: this file
# intentionally shares a basename and must not import itself.
import importlib.util
spec=importlib.util.spec_from_file_location('supplier71_browser_transport',OLD/'tests/supplier_money71/browser_runtime.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
from scope71 import allowed as old_allowed,U

def allowed(path,method,scope_path=None):
 return old_allowed(path,method,scope_path)or(method=='GET'and bool(re.fullmatch('/pembelian/tagihan/'+U,path)))
class ActualHTTP(base.ActualHTTP):
 def __init__(self,out,module='supplier71',runtime_receipt=None):
  assert module=='supplier71'and runtime_receipt is None
  self.path_guard=allowed;pointer=F/'HTTP-RUNTIME73-CURRENT.json';name=json.loads(pointer.read_text())['receipt']if pointer.exists()else'HTTP-RUNTIME73-START.json';assert name in('HTTP-RUNTIME73-START.json','HTTP-RUNTIME73-PRODUCTION-START.json')
  self.rep=json.loads((F/name).read_text());assert self.rep['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'
  self.cid=self.rep['container'];self.port=self.rep['port'];self.out=out
  import httpx
  self.cookies=httpx.Cookies();assert self.cid=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
  meta=json.loads(subprocess.check_output(D+['inspect',self.cid]))[0];assert meta['State']['Running']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
  assert self.rep['database'].startswith('uji_lajur_payment73_')and self.rep['module'][1]=='b2e300d9ed14e26147b02bff8231fc5073c444a301b02aa7a46699b31c6b04cf'
  for n,pin in self.rep['source_manifest'].items():
   p=ROOT/'rebuild'/n if n.startswith('app/')else ROOT/n if n.startswith('frontend/dist/')else ROOT/'rebuild/start.py'if n=='start.py'else None
   if p is not None:assert hashlib.sha256(p.read_bytes()).hexdigest()==pin,'Source changed: '+n
base.FOLDER=F;base.ROOT=ROOT;base.ActualHTTP=ActualHTTP
base.transport.allowed_fixture_path=lambda path,module='supplier71',method='GET':module=='supplier71'and allowed(path,method)
Browser=base.Browser
ORIGIN=base.ORIGIN

# Trust only this proxy's ephemeral public key in the owned disposable browser.
# No global trust/keychain change, blanket certificate-ignore flag, or DB TLS change.
class Browser(base.Browser):
 def __enter__(self):
  import base64,os
  from urllib.parse import urlsplit
  self.out.joinpath('tmp').mkdir(mode=0o700);os.environ['RUNNER_TEMP']=str(self.out/'tmp')
  try:
   self.rpc=ActualHTTP(self.out/'rpc.jsonl',self.module,self.runtime_receipt)
   self.proxy=self.stack.enter_context(base.transport.StrictOriginProxy(self.rpc,self.rep,module=self.module));self.proxy.phase='bootstrap-no-context'
   cert=Path(self.proxy.private.name)/'server.crt'
   pem=subprocess.check_output(['openssl','x509','-in',str(cert),'-pubkey','-noout'])
   der=subprocess.check_output(['openssl','pkey','-pubin','-outform','DER'],input=pem)
   spki=base64.b64encode(hashlib.sha256(der).digest()).decode()
   self.rep['fixture_certificate_trust']=dict(method='Exact ephemeral proxy SPKI, disposable browser only',spki_sha256_base64=spki,global_trust_changed=False,db_tls='verify-full unchanged');self.save()
   self.pw=base.sync_playwright().start();self.stack.callback(self.pw.stop)
   self.browser=self.pw.chromium.launch(headless=True,proxy=dict(server=self.proxy.url,bypass='<-loopback>'),args=['--disable-quic','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--ignore-certificate-errors-spki-list='+spki]);self.stack.callback(self.browser.close)
   self.proxy.phase='application-context';self.proxy.case=dict(width=self.width,who=self.who)
   self.context=self.browser.new_context(viewport=dict(width=self.width,height=900 if self.width>760 else 844),locale='id-ID',ignore_https_errors=False,service_workers='block',proxy=dict(server=self.proxy.url,bypass='<-loopback>'));self.stack.callback(self.context.close)
   def guard(route):
    u=urlsplit(route.request.url)
    if u.scheme+'://'+u.netloc!=ORIGIN or not self.rpc.path_guard(u.path,route.request.method):self.rep['blocked_requests'].append(dict(path=u.path,method=route.request.method));route.abort()
    else:route.continue_()
   self.context.route('**/*',guard);self.page=self.context.new_page();self.page.set_default_timeout(30000);self.page.on('pageerror',lambda e:self.rep['page_errors'].append(str(e)));return self
  except BaseException:self.stack.close();raise

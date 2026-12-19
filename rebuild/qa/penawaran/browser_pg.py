"""Real quote app/auth/SQL in Chromium on the isolated Linux fixture.

Only transport is adapted: strict local CONNECT TLS enters the actual ASGI app;
the validated synthetic DNS/database alias maps to loopback PostgreSQL TLS.
No session, principal, CSRF, catalogue gate, route or SQL writer is mocked.
No lifespan/startup worker, hosted request, or external network is started.
"""
from contextlib import ExitStack
from collections import Counter
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import hashlib
import importlib
import importlib.metadata
from functools import wraps
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
import tempfile
import threading
import time
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import UUID
import psycopg

HOST='quote-fixture.up.railway.app'
ORIGIN='https://'+HOST
BASE='/penjualan/penawaran'
# Exact authorities whose SHA256 identities matched the blocked47576938614
# receipt. Every endpoint below remains blocked: never a forwarding allowlist.
KNOWN_BLOCKED_CHROME_AUTHORITIES=('www.google.com:443','content-autofill.googleapis.com:443','accounts.google.com:443','optimizationguide-pa.googleapis.com:443','update.googleapis.com:443','redirector.gvt1.com:443','www.gstatic.com:443')
KNOWN_BLOCKED_CHROME_SHA={hashlib.sha256(value.encode()).hexdigest():value for value in KNOWN_BLOCKED_CHROME_AUTHORITIES}
BLOCKED_BROWSER_ENDPOINTS=frozenset([('CONNECT',authority,'')for authority in KNOWN_BLOCKED_CHROME_AUTHORITIES]+[('GET','clients2.google.com','/time/1/current')])
BROWSER_SERVICE_REFERENCES=(
 'https://github.com/microsoft/playwright/issues/42910',
 'https://chromium.googlesource.com/chromium/src.git/+/b9ff62bb6ff2143fc168dff0e3392e4335de1b8a/components/autofill/core/browser/crowdsourcing/autofill_crowdsourcing_manager.cc',
 'https://chromium.googlesource.com/chromium/src/+/refs/heads/lkgr/components/optimization_guide/core/optimization_guide_features.cc',
 'https://support.google.com/chrome/a/answer/6350036')

def classify_blocked_browser_attempts(events):
 """Classify already-denied process requests; never authorize network traffic.

 The bootstrap probe proves only its own pre-context observations. Later known
 service endpoints are outside observed application contexts, not proven to be
 pre-context traffic or attributed by an exact Chromium-version NetLog.
 """
 known=[];unknown=[]
 for index,event in enumerate(events):
  signature=(event.get('method'),event.get('authority'),event.get('path_without_query'))
  exact=(event.get('layer')=='proxy'and event.get('disposition')=='BLOCKED_403_NO_DNS_OR_FORWARD'
   and event.get('phase')in('bootstrap-no-context','application-context')
   and event.get('userinfo_present')is False and event.get('fragment_present')is False
   and signature in BLOCKED_BROWSER_ENDPOINTS)
  if signature[0]=='CONNECT':
   exact=exact and event.get('target_sha256')==hashlib.sha256((signature[1]or'').encode()).hexdigest()
  else:exact=exact and event.get('absolute_http_target')is True
  if exact:
   known.append(dict(event_index=index,method=signature[0],authority=signature[1],path_without_query=signature[2],observation='before-any-application-context'if event['phase']=='bootstrap-no-context'else'after-context-start-outside-observed-application-context'))
  else:unknown.append(index)
 return dict(label='blocked Chromium service attempts outside observed application context',known_blocked_attempts=len(known),known_observations=known,unknown_or_application_event_indices=unknown,all_events_retained=True,network_policy='Every listed attempt received 403; no DNS or forwarding',references=list(BROWSER_SERVICE_REFERENCES),limits='Only bootstrap-phase observations prove pre-context origin; later attribution uses exact endpoint identity and upstream browser-service references, not exact-version NetLog')

def need(ok,message):
 if not ok:raise AssertionError(message)

def request_key(method,url):return method,hashlib.sha256(url.encode()).hexdigest()

def shipping_fixture_enabled(module):
 return module=='pemesanan'and os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('LAJUR_PENGIRIMAN_QA_FIXTURE')=='PENGIRIMAN46_CORE_ONLY'and not any(k.startswith('RAILWAY_')for k in os.environ)

def allowed_fixture_path(path,module='penawaran',method='GET'):
 need(module in('penawaran','pemesanan'),'Fixed commercial module required')
 bases=(BASE,)if module=='penawaran'else(BASE,'/penjualan/pemesanan')
 if shipping_fixture_enabled(module):
  if path=='/penjualan/pengiriman'or path.startswith('/penjualan/pengiriman/'):
   return method in('GET','POST')
  if path in('/penjualan/piutang','/persediaan/kartu-stok'):return method=='GET'
 return path in('/login','/perusahaan','/draf','/keluar','/logout','/favicon.ico')or any(path==base or path.startswith(base+'/')for base in bases)

class StrictOriginProxy:
 """Terminate only the synthetic CONNECT origin; never forward or resolve it."""
 def __init__(self,client,report,*,module='penawaran'):
  need(module in('penawaran','pemesanan'),'Fixed commercial module required');self.module=module
  self.client,self.report=client,report;self.case={};self.phase='before-browser';self.started=time.monotonic();self.lock=threading.Lock();self.active_lock=threading.Lock();self.sockets=set();self.handlers=set()
 def __enter__(self):
  self.private=tempfile.TemporaryDirectory(prefix='quote43-browser-tls-',dir=os.environ['RUNNER_TEMP'])
  key=Path(self.private.name)/'server.key';cert=Path(self.private.name)/'server.crt'
  subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN='+HOST,'-addext','subjectAltName=DNS:'+HOST,'-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
  os.chmod(key,0o600);os.chmod(cert,0o600)
  tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.minimum_version=ssl.TLSVersion.TLSv1_2;tls.set_alpn_protocols(['http/1.1']);tls.load_cert_chain(str(cert),str(key));fixture=self
  class Origin(BaseHTTPRequestHandler):
   protocol_version='HTTP/1.1'
   def __init__(self,request,address,server,*,case):
    self.fixture_case=case;super().__init__(request,address,server)
   def log_message(self,*args):pass
   def do_GET(self):self.forward()
   def do_POST(self):self.forward()
   def forward(self):
    case=dict(self.fixture_case);parsed=urlsplit(self.path)
    allowed=allowed_fixture_path(parsed.path,fixture.module,self.command)
    if self.headers.get('Host')!=HOST or parsed.scheme or parsed.netloc or not self.path.startswith('/')or not allowed:
     fixture.report['external_requests'].append(dict(layer='inner-http',host=self.headers.get('Host',''),path=parsed.path,method=self.command));self.send_error(403);self.close_connection=True;return
    length=self.headers.get('Content-Length','0')
    if self.headers.get('Transfer-Encoding')or not re.fullmatch('[0-9]{1,6}',length)or int(length)>65536:
     self.send_error(413);self.close_connection=True;return
    body=self.rfile.read(int(length))
    if len(body)!=int(length):self.close_connection=True;return
    with fixture.lock:
     fixture.client.cookies.clear()
     try:response=fixture.client.request(self.command,self.path,headers=list(self.headers.raw_items()),content=body,follow_redirects=False)
     finally:fixture.client.cookies.clear()
    need(not response.headers.get('content-encoding'),'Unexpected ASGI compression in fixture transport')
    need('x-lajur-qa-transport-id'not in response.headers,'Application unexpectedly owns the fixture transport header')
    event=dict(case,method=self.command,path=parsed.path,url_sha256=request_key(self.command,ORIGIN+self.path)[1],transport_id=secrets.token_hex(16),status=response.status_code,browser_cookie_present=bool(self.headers.get('Cookie')),set_cookie_count=len(response.headers.get_list('set-cookie')),delivered=False)
    fixture.report['http'].append(event)
    self.send_response_only(response.status_code)
    # Business headers, including EVERY Set-Cookie and the unchanged303 Location,
    # are emitted verbatim. Only hop-by-hop/body framing belongs to this server.
    for name,value in response.headers.multi_items():
     if name.lower()not in('connection','transfer-encoding','content-length'):self.send_header(name,value)
    self.send_header('X-Lajur-QA-Transport-Id',event['transport_id'])  # Fixture correlation only; never a business/auth value.
    self.send_header('Content-Length',str(len(response.content)));self.send_header('Connection','close');self.end_headers();self.close_connection=True
    try:self.wfile.write(response.content);self.wfile.flush();event['delivered']=True
    except (BrokenPipeError,ConnectionResetError,ssl.SSLError):pass  # Browser may cancel an obsolete preview.
  class Connect(BaseHTTPRequestHandler):
   protocol_version='HTTP/1.1'
   def log_message(self,*args):pass
   def do_GET(self):self.reject()
   def do_POST(self):self.reject()
   def reject(self):
    digest=hashlib.sha256(self.path.encode()).hexdigest();authority=None;path=None;has_query=False;userinfo=None;fragment=None;absolute_http=False
    try:
     parsed=urlsplit('//'+self.path if self.command=='CONNECT'else self.path)
     endpoint=parsed if parsed.hostname else urlsplit('//'+self.headers.get('Host',''))
     authority=(endpoint.hostname or'')+(':'+str(endpoint.port)if endpoint.port is not None else'')
     path=''if self.command=='CONNECT'else parsed.path[:200];has_query=bool(parsed.query)
     userinfo=endpoint.username is not None or endpoint.password is not None;fragment=bool(parsed.fragment);absolute_http=parsed.scheme=='http'and bool(parsed.netloc)
    except ValueError:pass
    fixture.report['external_requests'].append(dict(layer='proxy',target_sha256=digest,method=self.command,authority=authority,path_without_query=path,query_present=has_query,userinfo_present=userinfo,fragment_present=fragment,absolute_http_target=absolute_http,phase=fixture.phase,elapsed_seconds=round(time.monotonic()-fixture.started,3),matched_prior_authority_signature=KNOWN_BLOCKED_CHROME_SHA.get(digest),disposition='BLOCKED_403_NO_DNS_OR_FORWARD'))
    self.send_error(403);self.close_connection=True
   def do_CONNECT(self):
    if self.path!=HOST+':443'or self.client_address[0]!='127.0.0.1':self.reject();return
    case=dict(fixture.case);fixture.report['connects'].append(dict(case,target=self.path))
    self.send_response_only(200,'Connection established');self.end_headers();self.wfile.flush();self.close_connection=True
    secured=tls.wrap_socket(self.connection,server_side=True,do_handshake_on_connect=False);secured.settimeout(10)
    thread=threading.current_thread()
    with fixture.active_lock:fixture.sockets.add(secured);fixture.handlers.add(thread)
    try:secured.do_handshake();Origin(secured,self.client_address,self.server,case=case)
    except (OSError,ssl.SSLError):pass  # Closed/cancelled Chromium preconnections have no application effect.
    except Exception as error:fixture.report['proxy_errors'].append(dict(error_type=type(error).__name__))
    finally:
     secured.close()
     with fixture.active_lock:fixture.sockets.discard(secured);fixture.handlers.discard(thread)
  self.server=ThreadingHTTPServer(('127.0.0.1',0),Connect);self.server.daemon_threads=True
  self.thread=threading.Thread(target=self.server.serve_forever,kwargs=dict(poll_interval=.1),daemon=True);self.thread.start();self.url='http://127.0.0.1:'+str(self.server.server_port)
  self.report['transport']=dict(kind='strict-loopback-CONNECT-TLS-to-actual-ASGI',connect_allowlist=[HOST+':443'],certificate='ephemeral self-signed SAN; browser exception only in this isolated proxy context',postgres='verify-full unchanged',framing='HTTP1.1 Connection close; buffered ASGI body, no paint/performance claim')
  return self
 def __exit__(self,kind,value,traceback):
  self.server.shutdown()
  with self.active_lock:sockets=list(self.sockets);threads=list(self.handlers)
  for connection in sockets:
   try:connection.shutdown(socket.SHUT_RDWR)
   except OSError:pass
   connection.close()
  deadline=time.monotonic()+50
  for thread in threads:thread.join(timeout=max(0,deadline-time.monotonic()))
  self.server.server_close();self.thread.join(timeout=2);self.private.cleanup()
  closed=not self.thread.is_alive()and not any(thread.is_alive()for thread in threads);self.report['proxy_closed']=closed
  if not closed:self.report['proxy_errors'].append(dict(error_type='UnfinishedProxyThreads'))
  if kind is None:need(closed,'Fixture proxy request threads did not stop')

def observe_requests(context,report,width,theme):
 events={}
 def observe_page(page):
  def websocket_opened(websocket):
   parsed=urlsplit(websocket.url)
   report['websockets'].append(dict(width=width,theme=theme,scheme=parsed.scheme,host=parsed.hostname or'',path_without_query=parsed.path[:200],query_present=bool(parsed.query)))
  page.on('websocket',websocket_opened)
 def seen(request):
  parsed=urlsplit(request.url);event=dict(width=width,theme=theme,method=request.method,path=parsed.path,url_sha256=request_key(request.method,request.url)[1],finished=False)
  events[request]=event;report['browser_requests'].append(event)
  if parsed.scheme!='https'or parsed.netloc!=HOST:report['external_requests'].append(dict(layer='browser',host=parsed.netloc,path=parsed.path,method=request.method))
 def responded(response):
  event=events.get(response.request)
  if event is not None:event.update(status=response.status,transport_id=response.headers.get('x-lajur-qa-transport-id'))
 def finished(request):
  event=events.get(request)
  if event is not None:event['finished']=True
 def failed(request):
  event=events.get(request)
  if event is not None:event['failure']=request.failure
 context.on('page',observe_page)  # Installed before new_page/goto; includes any popup in this context.
 context.on('request',seen);context.on('response',responded);context.on('requestfinished',finished);context.on('requestfailed',failed)

def reconcile_requests(report):
 key=lambda row:(row.get('width'),row.get('theme'),row['method'],row['url_sha256'])
 served=Counter(key(row)for row in report['http']);by_key={key(row):row for row in report['http']};cancelled=[];missing=[]
 origin_ids={row['transport_id']:row for row in report['http']};status_errors=[];checked_ids=set();matched_statuses=0
 need(len(origin_ids)==len(report['http']),'Fixture transport generated duplicate response identities')
 # A cancelled preview can precede a completed request with the same URL.
 # Match observed response identities first; cancellation must not consume its
 # later completed response's only origin event. All mismatch checks stay strict.
 for event in sorted(report['browser_requests'],key=lambda event:'status'not in event):
  ident=key(event)
  if 'status'in event:
   transport_id=event.get('transport_id');origin=origin_ids.get(transport_id)
   if not origin or transport_id in checked_ids or key(origin)!=ident or origin['status']!=event['status']:
    status_errors.append(dict(method=event['method'],path=event['path'],browser_status=event['status'],origin_status=origin['status']if origin else None))
   else:matched_statuses+=1
   checked_ids.add(transport_id)
  elif event.get('finished'):status_errors.append(dict(method=event['method'],path=event['path'],error_type='CompletedWithoutObservedResponse'))
  allowed_cancel=not event.get('finished')and event.get('failure')=='net::ERR_ABORTED'and event['method']=='POST'and event['path'].endswith('/pratinjau')
  if 'status'not in event and not allowed_cancel:
   missing.append(event)
  elif served[ident]:served[ident]-=1
  elif allowed_cancel:cancelled.append(dict(path=event['path'],method=event['method']))
  else:missing.append(event)
 favicon=lambda row:row['method']=='GET'and row['path']=='/favicon.ico'
 extra=[by_key[ident]for ident,count in served.items()for _ in range(count)if count>0 and not favicon(by_key[ident])]
 report['request_reconciliation']=dict(browser_events=len(report['browser_requests']),origin_http_events=len(report['http']),completed_response_statuses_matched=matched_statuses,response_status_mismatches=status_errors,correlation='fixture-only response ID; actual status/Location/Set-Cookie unchanged',cancelled_previews_before_http=len(cancelled),unmatched_browser=len(missing),unmatched_business_http=len(extra),unobserved_browser_internal_favicon=sum(count for ident,count in served.items()if count>0 and favicon(by_key[ident])))
 need(not missing and not extra and not status_errors,'Browser request/response chain escaped or disagreed with strict origin proxy')

def connection_observation162(connections):
 """QA-only state observation; no SQL, credentials, ownership or lease inference."""
 states=[]
 for ordinal,connection in enumerate(connections,1):
  try:
   closed=connection.closed
   states.append(dict(ordinal=ordinal,closed=closed if type(closed)is bool else None))
  except Exception as error:
   states.append(dict(ordinal=ordinal,closed=None,state_error_type=type(error).__name__))
 return dict(created=len(states),closed=sum(row['closed']is True for row in states),
             open_ordinals=[row['ordinal']for row in states if row['closed']is False],
             unknown_ordinals=[row['ordinal']for row in states if row['closed']is None],
             states=states)

def close_fixture_identity_idle164(pool,connections,report):
 """Use the existing process-exit idle-pool hook, only for owned QA connections.
 Never close active/unowned connections to satisfy the leak assertion.
 """
 with pool._CONDITION:
  need(pool._PID==os.getpid(),'Fixture pool belongs to another process')
  need(pool._ACTIVE==0 and not pool._WAITERS,'Fixture identity leases still active')
  idle=[item[0]for item in pool._IDLE]
  tracked={id(connection)for connection in connections}
  open_app={id(connection)for connection in connections if not connection.closed}
  idle_ids={id(connection)for connection in idle}
  need(len(idle)==len(idle_ids)and idle_ids<=tracked,'Fixture pool owns an untracked connection')
  need(open_app==idle_ids,'Unclosed application connection is not an owned idle lease')
 report.setdefault('db_connection_observations',{})['before_identity_teardown']=connection_observation162(connections)
 # This is the same public hook registered with atexit by the unchanged pool.
 pool.close_idle()
 report['db_connection_observations']['after_identity_teardown']=connection_observation162(connections)
 with pool._CONDITION:
  need(not pool._IDLE and pool._ACTIVE==0 and not pool._WAITERS,'Identity teardown incomplete')

def run(base,passwords,companies,products,customers,out,*,module='penawaran',flow=None):
 """Use only initialized quote43 fixture; never seed or reset it."""
 need(module in('penawaran','pemesanan'),'Fixed commercial module required')
 is_order=module=='pemesanan';tag='44'if is_order else'43'
 marker=('LAJUR_ORDER_QA_FIXTURE','PS44_CORE_ONLY')if is_order else('LAJUR_QUOTE_QA_FIXTURE','PN43_CORE_ONLY')
 need(os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get(marker[0])==marker[1],'Authorized Linux fixture only')
 need(not any(k.startswith('RAILWAY_')for k in os.environ),'No Railway context permitted')
 need(base['host']=='fixture-quote43.railway.internal'and base['hostaddr']=='127.0.0.1'and base['port']==5432 and base['dbname']=='postgres'and base['sslmode']=='verify-full','Strict fixture transport required')
 ca=Path(base['sslrootcert']).resolve();need(ca.is_relative_to(Path(os.environ['RUNNER_TEMP']).resolve()),'Disposable fixture CA required')
 need(len(passwords)==5 and len(set(passwords))==5,'Five isolated fixture identities required')
 need(importlib.metadata.version('playwright')=='1.56.0','Pinned Playwright1.56.0 required')
 from playwright.sync_api import sync_playwright
 from fastapi.testclient import TestClient
 from app import db
 gate=importlib.import_module('app.'+module+'_gate');reads=importlib.import_module('app.'+module+'_read')
 table_name='pemesanan44'if is_order else'penawaran43'
 from app.konfigurasi import database
 need(gate.pinned(),'Browser integration cannot pass with an unpinned commercial gate')
 out=Path(out);out.mkdir(parents=True,exist_ok=True);pictures=out/'screenshots';pictures.mkdir(exist_ok=True)
 role_secrets=dict(zip(('lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b'),passwords[:3]));connections=[]
 def fixture_connect(user,password):
  # Keep configuration validation. Adapt only synthetic physical transport.
  config=database(dict(os.environ))
  need(config.host==base['host']and config.nama=='quote_fixture43'and config.pengguna=='lajur_pilot_identity'and config.ca==str(ca),'Synthetic app configuration changed')
  need(user in role_secrets and secrets.compare_digest(password,role_secrets[user]),'Unexpected database identity requested')
  connection=psycopg.connect(**base,user=user,password=password)
  need(connection.pgconn.ssl_in_use,'Database transport lost verified TLS');connections.append(connection);return connection
 def read_quote(who,ident,*,module=None):
  need(module in(None,'penawaran','pemesanan'),'Fixed commercial read scope required')
  name=table_name if module is None else {'penawaran':'penawaran43','pemesanan':'pemesanan44'}[module]
  with psycopg.connect(**base,user='lajur_pilot_'+who,password=role_secrets['lajur_pilot_'+who])as connection:
   if ident is None:return connection.execute('SELECT count(*)FROM lajur.'+name).fetchone()[0]
   rows=connection.execute('SELECT revisi,status,snapshot FROM lajur.versi_'+name+' WHERE akar_id=%s ORDER BY revisi',(ident,)).fetchall()
   number=connection.execute('SELECT nomor FROM lajur.'+name+' WHERE id=%s',(ident,)).fetchone();return rows,number
 report=dict(status='STARTED_BROWSER_FIXTURE',source_sha=os.environ['LAJUR_QUOTE_QA_SHA'],playwright='1.56.0',checks=[],http=[],browser_requests=[],connects=[],proxy_errors=[],page_errors=[],loader_errors=[],external_requests=[],websockets=[],known_blocked_authority_identity_evidence=[dict(authority=value,sha256=hashlib.sha256(value.encode()).hexdigest(),policy='exact process-endpoint classification only; always blocked, never forwarded')for value in KNOWN_BLOCKED_CHROME_AUTHORITIES],browser_process_reference='https://github.com/microsoft/playwright/issues/42910',limits=['not hosted or production evidence','actual browser TLS/redirects/cookies through strict local proxy with ephemeral fixture certificate','ASGI responses buffered through serial adapter; no paint/performance claim','synthetic DNS/database alias maps only to existing loopback PostgreSQL verify-full TLS fixture','application lifespan/workers not started; request-path QA only'])
 settings=dict(LAJUR_DB_HOST=base['host'],LAJUR_DB_NAME='quote_fixture43',LAJUR_DB_USER='lajur_pilot_identity',LAJUR_DB_PASSWORD=passwords[0],LAJUR_DB_CA=str(ca),LAJUR_ROLE_PASSWORDS_JSON=json.dumps(role_secrets),LAJUR_PUBLIC_HOST=HOST,LAJUR_CSRF_SECRET=secrets.token_urlsafe(48),LAJUR_PENAWARAN_ENABLED='1',LAJUR_PEMESANAN_ENABLED='1'if is_order else'0',LAJUR_POSTING_ENABLED='0',LAJUR_FAKTUR_JASA_ENABLED='0',LAJUR_JURNAL_MANUAL_ENABLED='0',LAJUR_JURNAL_BERULANG_RUNNER_ENABLED='0',LAJUR_BIAYA_DIMUKA_RUNNER_ENABLED='0')
 if shipping_fixture_enabled(module):
  # Enable actual report routes for this explicit synthetic workflow only.
  # Proxy policy still denies every unrelated transaction endpoint.
  settings.update(LAJUR_POSTING_ENABLED='1',LAJUR_FAKTUR_JASA_ENABLED='1',LAJUR_KONTAK_ENABLED='1',LAJUR_PRODUK_ENABLED='1',LAJUR_PERSEDIAAN_ENABLED='1',LAJUR_SALDO_AWAL_ENABLED='1',LAJUR_NOMOR_JURNAL_ENABLED='1',LAJUR_PENJUALAN_BARANG_ENABLED='1')
 failure=None
 try:
  with ExitStack()as stack:
   stack.enter_context(patch.dict(os.environ,settings));stack.enter_context(patch.object(db,'_connect',side_effect=fixture_connect))
   def diagnostic_read(name):
    original=getattr(reads,name)
    @wraps(original)
    def measured(*args,**kwargs):
     try:return original(*args,**kwargs)
     except Exception as error:
      # Observe and rethrow unchanged. No SQL, bind values, headers or cookies.
      report['loader_errors'].append(dict(boundary=name,error_type=type(error).__name__,sqlstate=getattr(error,'sqlstate',None)))
      (out/('BROWSER'+tag+'-LOADER-ERRORS.json')).write_text(json.dumps(report['loader_errors'],indent=2));raise
    return measured
   for name in('listing','options','source'):stack.enter_context(patch.object(reads,name,diagnostic_read(name)))
   app=importlib.import_module('app.main').app
   from app import identity_pool118
   stack.callback(close_fixture_identity_idle164,identity_pool118,connections,report)
   # No TestClient context manager: unrelated startup workers stay stopped.
   client=TestClient(app,base_url=ORIGIN,follow_redirects=False,raise_server_exceptions=False);stack.callback(client.close)
   proxy=stack.enter_context(StrictOriginProxy(client,report,module=module))
   with sync_playwright()as playwright:
    chrome=os.environ.get('CHROME_BIN','');need(chrome and Path(chrome).is_file(),'Existing Linux Chromium executable required')
    proxy_settings=dict(server=proxy.url,bypass='<-loopback>')
    # Chromium applies resolver mappings to the proxy endpoint too. Exclude
    # only its numeric loopback address; every origin hostname stays blocked.
    # https://www.chromium.org/developers/design-documents/network-stack/socks-proxy/
    browser_args=['--disable-quic','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']
    report['transport']['resolver_rules']='MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'
    proxy.phase='bootstrap-no-context';before_probe=len(report['external_requests']);probe_started=time.monotonic()
    browser=playwright.chromium.launch(headless=True,executable_path=chrome,proxy=proxy_settings,args=browser_args);report['chromium']=browser.version
    try:
     need(not browser.contexts,'Bootstrap probe requires zero test contexts')
     time.sleep(3)  # Browser process network only; no application page exists.
     need(not browser.contexts and not report['http'],'Bootstrap probe unexpectedly opened an application context/request')
     report['bootstrap_no_context_probe']=dict(status='DIAGNOSTIC_ONLY_NOT_QA_PASS',seconds=round(time.monotonic()-probe_started,3),application_contexts=0,application_http_requests=0,blocked_proxy_attempts=len(report['external_requests'])-before_probe,unknowns_remain_hold=True)
     proxy.phase='application-context'
     for width in(1366,390):
      for theme in('light','dark'):
       who='a'if theme=='light'else'b';company=companies['lajur_pilot_'+who]
       proxy.case=dict(width=width,theme=theme)
       context=browser.new_context(viewport=dict(width=width,height=900),service_workers='block',color_scheme=theme,proxy=proxy_settings,ignore_https_errors=True)
       observe_requests(context,report,width,theme)
       context.add_init_script('try{localStorage.setItem("lajur.theme.v1",'+json.dumps(theme)+')}catch(e){}')
       page=context.new_page();page.set_default_timeout(15000);page.on('pageerror',lambda error:report['page_errors'].append(str(error)))
       def ready():
        page.locator('#loading-state').wait_for(state='hidden');need('Data belum dapat ditampilkan'not in page.locator('#main-content').inner_text(),'Real app loader failed')
       def editor():
        ready();value=page.locator('form[data-quote-editor][data-loading="0"]');need(value.count()==1,'Exactly one live quote editor required');return value
       def metrics(label):
        value=page.evaluate('''()=>({viewport:innerWidth,width:document.documentElement.scrollWidth,headings:[...document.querySelectorAll('h1')].filter(e=>e.getClientRects().length).length,brokenLabels:[...document.querySelectorAll('label[for]')].filter(e=>e.getClientRects().length&&!e.control).map(e=>e.htmlFor),theme:document.documentElement.dataset.theme})''')
        need(value['width']<=width+1 and value['headings']==1 and not value['brokenLabels'],'Layout/label regression: '+label);need(value['theme']==theme,'Theme lost: '+label);report['checks'].append(dict(case=label,width=width,theme=theme,metrics=value))
       try:
        (flow or _flow)(page,context,who,company,width,theme,customers,products,passwords,editor,ready,metrics,read_quote,pictures,report)
       except Exception:
        try:
         page.screenshot(path=str(pictures/(str(width)+'-'+theme+'-failure.png')),full_page=True)
         report['failure_screenshot']=str(width)+'-'+theme+'-failure.png'
        except Exception as capture_error:report['failure_capture_error_type']=type(capture_error).__name__
        raise
       finally:context.close()
    finally:browser.close()
   client.cookies.clear()
  report['blocked_browser_service_classification']=classify_blocked_browser_attempts(report['external_requests'])
  need(not report['blocked_browser_service_classification']['unknown_or_application_event_indices']and not report['websockets']and not report['page_errors']and not report['loader_errors']and not report['proxy_errors'],'Unknown/application external request, unexpected WebSocket, or uncaught browser/loader/proxy error')
  need(not any(e['status']>=500 for e in report['http']),'App server error during browser QA')
  report.setdefault('db_connection_observations',{})['after_client_close']=connection_observation162(connections)
  need(all(c.closed for c in connections),'App leaked database connections')
  report.update(status='PASS_BROWSER_ACTUAL_ASGI_AUTH_AND_POSTGRES_FIXTURE',application_connections=len(connections),connections_closed=True)
 except Exception as error:
  failure=error;message=str(error)
  for secret in passwords:message=message.replace(secret,'[redacted]')
  report.update(status='FAIL_BROWSER_FIXTURE',failure_type=type(error).__name__,failure=message[:2000])
 finally:
  report['blocked_browser_service_classification']=classify_blocked_browser_attempts(report['external_requests'])
  observations=report.setdefault('db_connection_observations',{})
  observations['before_fixture_cleanup']=connection_observation162(connections)
  for connection in connections:
   if not connection.closed:connection.close()
  observations['after_fixture_cleanup']=connection_observation162(connections)
  try:reconcile_requests(report)
  except Exception as reconciliation_error:
   if failure is None:
    failure=reconciliation_error;report.update(status='FAIL_BROWSER_FIXTURE',failure_type=type(reconciliation_error).__name__,failure='Browser/proxy request reconciliation failed')
  serialized=json.dumps(report,indent=2)
  for secret in(*passwords,settings['LAJUR_CSRF_SECRET']):serialized=serialized.replace(secret,'[redacted]')
  (out/('BROWSER'+tag+'-REPORT.json')).write_text(serialized)
 if failure is not None:raise AssertionError('Commercial browser fixture failed; inspect sanitized BROWSER'+tag+'-REPORT.json')from None
 return report

def _flow(page,context,who,company,width,theme,customers,products,passwords,editor,ready,metrics,read_quote,pictures,report):
 def stable_preview(amount):
  page.wait_for_function('''expected=>{const f=document.querySelector('form[data-quote-editor][data-loading="0"]');return !!f&&/^[0-9a-f]{64}$/.test(f.elements.namedItem('fingerprint')?.value||'')&&f.querySelector('[data-quote-impact]')?.textContent.includes(expected)}''',arg=amount)
 def overview():
  # Ordinary blur/scroll only: keep keyboard assertions separate from visual
  # overview evidence, and wait again if blur emits a legitimate change event.
  page.evaluate('''()=>{document.activeElement?.blur();document.querySelector('.workspace')?.scrollTo({top:0,left:0,behavior:'instant'});window.scrollTo({top:0,left:0,behavior:'instant'})}''')
 # Real login/cookie issuance/session lookup/company UPDATE, no mocked identity.
 response=page.goto(ORIGIN+BASE);need(response.status==401,'Signed-out quote access was not denied')
 page.goto(ORIGIN+'/login');page.get_by_label('Email',exact=True).fill('admin-'+who+'@contoh.invalid');page.get_by_label('Kata sandi',exact=True).fill(passwords[3 if who=='a'else 4])
 page.get_by_role('button',name='Masuk ke Lajur',exact=True).click();page.wait_for_url(ORIGIN+'/draf')
 cookies={cookie['name']:cookie for cookie in context.cookies()}
 for name in('lajur_session','lajur_csrf'):
  need(name in cookies and cookies[name]['secure']and cookies[name]['httpOnly']and cookies[name]['sameSite']=='Strict','Authentication cookie attributes lost')
 need('lajur_login_csrf'not in cookies,'Expired login cookie remained')
 page.goto(ORIGIN+'/perusahaan');page.get_by_label('Perusahaan',exact=True).select_option(str(company));page.get_by_role('button',name='Masuk ke perusahaan',exact=True).click();page.wait_for_url(ORIGIN+'/draf')
 page.goto(ORIGIN+BASE);ready();metrics('list-after-real-login-company')
 before_cancel=read_quote(who,None)
 page.get_by_role('link',name='Tambah Penawaran',exact=True).click();cancelled=editor();cancelled.locator('[name=referensi]').fill('Dibatalkan tanpa simpan');cancelled.locator('[data-quote-cancel]').click();ready();need(read_quote(who,None)==before_cancel,'New form or Cancel allocated a quote')
 page.get_by_role('link',name='Tambah Penawaran',exact=True).click();form=editor()
 form.locator('[name=pelanggan]').select_option(str(customers[who]));form.locator('[name=tanggal]').fill('05-12-2026')
 reference='PN-BROWSER-'+str(width)+'-'+theme;form.locator('[name=referensi]').fill(reference);form.locator('[name=pesan]').fill('Pesan dua baris\nTidak berubah saat validasi')
 form.locator('[name="item.0.produk"]').select_option(str(products[who]));form.locator('[name="item.0.jumlah"]').fill('0');form.locator('[name="item.0.harga"]').fill('100');form.locator('[name="item.0.deskripsi"]').fill('Bahan contoh pertama')
 form.locator('[data-quote-add]').click();need(form.locator('[data-quote-row]').count()==2,'Add-row JavaScript did not bind to live editor')
 form.locator('[name="item.1.produk"]').select_option(str(products[who]));form.locator('[name="item.1.jumlah"]').fill('1');form.locator('[name="item.1.harga"]').fill('120');form.locator('[name="item.1.diskon_jenis"]').select_option('nominal');form.locator('[name="item.1.diskon"]').fill('20');form.locator('[name="item.1.deskripsi"]').fill('Baris kedua tetap terikat')
 key=form.locator('[name=permintaan]').input_value();action=form.get_attribute('action');ident=UUID(action.rsplit('/',1)[1])
 with page.expect_response(lambda response:response.url==ORIGIN+action and response.request.method=='POST')as failed:form.locator('[data-quote-save]').click()
 need(failed.value.status==422,'Zero quantity Save was not rejected');form=page.locator('form[data-quote-editor][data-loading="0"]');page.locator('#quote-error').wait_for(state='visible')
 need(form.locator('[name=permintaan]').input_value()==key and form.locator('[name=referensi]').input_value()==reference,'Validation lost request or reference')
 need(form.locator('[name="item.0.jumlah"]').input_value()=='0'and form.locator('[name="item.0.jumlah"]').get_attribute('aria-invalid')=='true','Invalid quantity not identified accessibly')
 need(form.locator('[name="item.1.deskripsi"]').input_value()=='Baris kedua tetap terikat','Paired row fields shifted after validation');invalid_rows,invalid_number=read_quote(who,ident);need(not invalid_rows and invalid_number is None,'Invalid Save allocated quote version or number')
 form.locator('[name="item.0.jumlah"]').fill('2.5')
 stable_preview('Rp 350,00')
 form.locator('[name=pelanggan]').focus();page.keyboard.press('Tab');need(form.evaluate('(f)=>f.contains(document.activeElement)'),'Keyboard focus escaped editor')
 stable_preview('Rp 350,00');page.locator('#quote-error').wait_for(state='hidden')
 overview();stable_preview('Rp 350,00');need(not page.locator('#quote-error').is_visible(),'Recognized field banner remained after latest valid preview')
 report['checks'].append(dict(case='recognized-field-banner-cleared-on-latest-valid-preview',width=width,theme=theme,total_minor=35000,keyboard_focus_retained=True))
 metrics('two-row-form-after-validation');page.screenshot(path=str(pictures/(str(width)+'-'+theme+'-form-overview.png')),full_page=False);page.screenshot(path=str(pictures/(str(width)+'-'+theme+'-form.png')),full_page=True)
 with page.expect_response(lambda response:response.url==ORIGIN+action and response.request.method=='POST')as saved:form.locator('[data-quote-save]').click()
 need(saved.value.status==303,'Single Save did not redirect');page.wait_for_url(ORIGIN+BASE+'/'+str(ident));ready()
 versions,number=read_quote(who,ident);need(len(versions)==1 and versions[0][2]['total_minor']==35000,'Create SQL total/version differs');need(number and re.fullmatch('PN-2026-[0-9]{6,}',number[0]),'Automatic quote number missing');need(page.locator('.quote-lines tbody tr').count()==2,'Detail does not display both items')
 page.get_by_role('link',name='Ubah Penawaran',exact=True).click();form=editor();form.locator('[name=referensi]').fill(reference+'-ubah');form.locator('[name="item.0.jumlah"]').fill('3.5');form.locator('[name="item.1.deskripsi"]').fill('Baris kedua diperbarui')
 page.wait_for_function('''()=>/^[0-9a-f]{64}$/.test(document.querySelector('form[data-quote-editor] input[name=fingerprint]')?.value||'')''')
 form.locator('[data-quote-save]').click();page.wait_for_url(ORIGIN+BASE+'/'+str(ident));ready();versions,_=read_quote(who,ident)
 need(len(versions)==2 and versions[0][2]['total_minor']==35000 and versions[1][2]['total_minor']==45000,'Edit overwrote source or calculated incorrectly');need(versions[1][2]['isian']['item'][1]['deskripsi']=='Baris kedua diperbarui','Edited row alignment differs in SQL')
 overview();metrics('edited-detail');page.screenshot(path=str(pictures/(str(width)+'-'+theme+'-detail.png')),full_page=True)
 page.locator('details.quote-evidence > summary').click();page.get_by_role('link',name='Versi 1',exact=True).click();ready()
 need('baca saja'in page.locator('#main-content').inner_text(),'Historical version not identified');need(page.get_by_role('link',name='Ubah Penawaran',exact=True).count()==0 and page.locator('form[data-quote-mark],form[data-quote-delete]').count()==0,'Historical version offers mutation');need('Rp 350,00'in page.locator('.quote-impact').inner_text(),'Historical amount changed')
 page.get_by_role('link',name='Buka versi terbaru',exact=True).click();ready();page.get_by_role('link',name='Hapus Penawaran',exact=True).click();ready();page.locator('form[data-quote-delete]').get_by_role('link',name='Batal',exact=True).click();ready();need(len(read_quote(who,ident)[0])==2,'Delete confirmation or Cancel mutated data')
 page.get_by_role('link',name='Hapus Penawaran',exact=True).click();ready();page.locator('form[data-quote-delete]').get_by_role('button',name='Hapus Penawaran',exact=True).click();page.wait_for_url(ORIGIN+BASE+'/'+str(ident));ready();versions,current_number=read_quote(who,ident)
 need(len(versions)==3 and versions[-1][1]=='dihapus'and current_number==number,'Delete did not preserve numbered audit versions');need(page.get_by_role('link',name='Ubah Penawaran',exact=True).count()==0,'Deleted quote offers Edit')
 report['checks'].append(dict(case='real-login-select-create-edit-history-cancel-delete',width=width,theme=theme,sql_versions=3,created_total_minor=35000,edited_total_minor=45000,auth_cookie_attributes_verified=True,invalid_input_retained=True))
 page.goto(ORIGIN+'/keluar');page.get_by_role('button',name='Keluar',exact=True).click();page.wait_for_url(ORIGIN+'/login');need(not any(c['name']in('lajur_session','lajur_csrf')for c in context.cookies()),'Logout did not clear authentication cookies')

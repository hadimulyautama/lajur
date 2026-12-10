"""Synthetic CONNECT origin→actualapp.main DockerRPC only. Source-only untilrootGO.
Browserexception appliesonlylocalselfsignedproxy; DB usesgenuine internal-loopback TLSverify-full.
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

DOCKER=['/usr/local/bin/docker','--context','desktop-linux']
HOST='kas-bank-fixture.up.railway.app'
ORIGIN='https://'+HOST
BASE='/pembelian'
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

HTTP_SCOPE_FILE='CLOSED_SUPPLIER71_SCOPE'
EXPECTED_CID='044a6f4635712734eb8b71d1b921886450883a59c63e724f325d7382e72c28e4'
def allowed_fixture_path(path,module='supplier71',method='GET'):
 need(module in('supplier71','lot72') and HTTP_SCOPE_FILE is not None,'Closed synthetic fixture scope required')
 if module=='lot72':from scope72 import allowed
 else:from scope71 import allowed
 return allowed(path,method,HTTP_SCOPE_FILE)

class StrictOriginProxy:
 """Terminate only the synthetic CONNECT origin; never forward or resolve it."""
 def __init__(self,client,report,*,module='supplier71'):
  need(module in('supplier71','lot72'),'Closed supplier/lot synthetic HTTP scope required');self.module=module
  self.client,self.report=client,report;self.case={};self.phase='before-browser';self.started=time.monotonic();self.lock=threading.Lock();self.active_lock=threading.Lock();self.sockets=set();self.handlers=set()
 def __enter__(self):
  self.private=tempfile.TemporaryDirectory(prefix='pengadaan67-browser-tls-',dir=os.environ['RUNNER_TEMP'])
  key=Path(self.private.name)/'server.key';cert=Path(self.private.name)/'server.crt'
  subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN='+HOST,'-addext','subjectAltName=DNS:'+HOST,'-addext','basicConstraints=critical,CA:FALSE','-addext','keyUsage=critical,digitalSignature,keyEncipherment','-addext','extendedKeyUsage=serverAuth','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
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
    if self.headers.get('Transfer-Encoding')or not re.fullmatch('[0-9]{1,7}',length)or int(length)>2097152:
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
    secured=tls.wrap_socket(self.connection,server_side=True,do_handshake_on_connect=False);secured.settimeout(45)
    thread=threading.current_thread()
    with fixture.active_lock:fixture.sockets.add(secured);fixture.handlers.add(thread)
    try:secured.do_handshake();Origin(secured,self.client_address,self.server,case=case)
    except (OSError,ssl.SSLError)as error:fixture.report['proxy_errors'].append(dict(error_type=type(error).__name__,reason=getattr(error,'reason',''),phase=fixture.phase))
    except Exception as error:fixture.report['proxy_errors'].append(dict(error_type=type(error).__name__))
    finally:
     secured.close()
     with fixture.active_lock:fixture.sockets.discard(secured);fixture.handlers.discard(thread)
  self.server=ThreadingHTTPServer(('127.0.0.1',0),Connect);self.server.daemon_threads=True
  self.thread=threading.Thread(target=self.server.serve_forever,kwargs=dict(poll_interval=.1),daemon=True);self.thread.start();self.url='http://127.0.0.1:'+str(self.server.server_port)
  self.report['transport']=dict(kind='strict-loopback-CONNECT-TLS-to-actual-ASGI',connect_allowlist=[HOST+':443'],certificate='ephemeral self-signed SAN; browser exception only in this isolated proxy context',postgres='network-none internal-loopback127.0.0.1; realPGTLSverify-full+genuineIAB; noRailwayperformanceclaim',framing='HTTP1.1 Connection close; buffered ASGI body, no paint/performance claim')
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
  allowed_cancel=not event.get('finished')and event.get('failure')=='net::ERR_ABORTED'and event['method']=='POST'and event['path'].endswith('/pratinjau')and allowed_fixture_path(event['path'],'pengadaan67','POST')
  if 'status'not in event and not allowed_cancel:
   missing.append(event)
  elif served[ident]:served[ident]-=1
  elif allowed_cancel:cancelled.append(dict(path=event['path'],method=event['method']))
  else:missing.append(event)
 favicon=lambda row:row['method']=='GET'and row['path']=='/favicon.ico'
 extra=[by_key[ident]for ident,count in served.items()for _ in range(count)if count>0 and not favicon(by_key[ident])]
 report['request_reconciliation']=dict(browser_events=len(report['browser_requests']),origin_http_events=len(report['http']),completed_response_statuses_matched=matched_statuses,response_status_mismatches=status_errors,correlation='fixture-only response ID; actual status/Location/Set-Cookie unchanged',cancelled_previews_before_http=len(cancelled),unmatched_browser=len(missing),unmatched_business_http=len(extra),unobserved_browser_internal_favicon=sum(count for ident,count in served.items()if count>0 and favicon(by_key[ident])))
 need(not missing and not extra and not status_errors,'Browser request/response chain escaped or disagreed with strict origin proxy')

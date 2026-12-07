"""Loopback-only QA transport; all requests stay in synthetic container.
The proxy buffers ASGI output, so it is not a stream performance measurement.
"""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import subprocess,json,base64
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):self.handle_request()
 def do_POST(self):self.handle_request()
 def handle_request(self):
  if not self.path.startswith('/kas-bank/1130/rekonsiliasi'):self.send_error(404);return
  size=int(self.headers.get('content-length',0))
  if size>100000:self.send_error(413);return
  req=dict(method=self.command,path=self.path,headers={k.lower():v for k,v in self.headers.items()},body=base64.b64encode(self.rfile.read(size)).decode())
  try:
   r=subprocess.run(['docker','exec','-i','lajur-kas-bank61-lifecycle-qa','/usr/local/bin/python','-B','/candidate/rebuild/qa/kas-bank60/browser_rpc61.py'],input=json.dumps(req),text=True,capture_output=True,timeout=30,check=True);result=json.loads(r.stdout);body=base64.b64decode(result['body'])
   self.send_response(result['status'])
   for k,v in result['headers'].items():self.send_header(k,v)
   self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
  except Exception:self.send_error(503,'Synthetic fixture bridge unavailable')
ThreadingHTTPServer(('127.0.0.1',18875),Handler).serve_forever()

"""Loopback QA transport, buffering ASGI. Never a performance benchmark."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import subprocess,json,base64,os
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):self.forward()
 def do_POST(self):self.forward()
 def forward(self):
  if not self.path.startswith(('/kas-bank','/jurnal/','/akun/','/health')):self.send_error(404);return
  size=int(self.headers.get('content-length',0))
  if size>100000:self.send_error(413);return
  req=dict(method=self.command,path=self.path,headers={k.lower():v for k,v in self.headers.items()},body=base64.b64encode(self.rfile.read(size)).decode())
  try:
   p=subprocess.run(['docker','exec','-i',os.environ.get('LAJUR_KAS_BANK_QA_CONTAINER','lajur-kas-bank-d7-recovery59'),'/usr/local/bin/python','-B','/candidate/rebuild/qa/kas-bank-des7/candidate_browser_rpc.py'],input=json.dumps(req),text=True,capture_output=True,timeout=45,check=True);r=json.loads(p.stdout);data=base64.b64decode(r['body']);self.send_response(r['status'])
   for k,v in r['headers'].items():self.send_header(k,v)
   self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
  except Exception:self.send_error(503,'Synthetic candidate unavailable')
ThreadingHTTPServer(('127.0.0.1',18875),Handler).serve_forever()

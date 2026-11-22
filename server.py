"""Static demo only: no data persistence, inbound mutation or external calls."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import re

ROOT=Path(__file__).resolve().parent
FILES={'/':('index.html','text/html; charset=utf-8'),
       '/core.js':('core.js','text/javascript; charset=utf-8'),
       '/app.js':('app.js','text/javascript; charset=utf-8'),
       '/lajur.css':('lajur.css','text/css; charset=utf-8'),
       '/demo.css':('demo.css','text/css; charset=utf-8')}
CONTENT={path:(ROOT/name).read_bytes() for path,(name,_) in FILES.items()}


class Handler(BaseHTTPRequestHandler):
    server_version='LajurDemo'
    sys_version=''
    def log_message(self,*args):pass
    def send_error(self,code,message=None,explain=None):
        body=b'Method unavailable';self.send_response(code)
        self.send_header('Content-Type','text/plain; charset=utf-8')
        self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store')
        self.end_headers();self.wfile.write(body)
    def _send(self,include_body=True):
        if self.path=='/ready':body=b'ok';kind='text/plain; charset=utf-8';status=200
        elif self.path in FILES:body=CONTENT[self.path];kind=FILES[self.path][1];status=200
        else:body=b'Not found';kind='text/plain; charset=utf-8';status=404
        self.send_response(status);self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        if include_body:self.wfile.write(body)
    def do_GET(self):self._send()
    def do_HEAD(self):self._send(False)
    def do_POST(self):self.send_error(405)
    def do_PUT(self):self.send_error(405)
    def do_DELETE(self):self.send_error(405)


class Server(ThreadingHTTPServer):
    daemon_threads=True
    def get_request(self):
        conn,address=super().get_request();conn.settimeout(5);return conn,address


if __name__=='__main__':
    port=os.environ.get('PORT','')
    if not re.fullmatch(r'[0-9]{1,5}',port) or not 1<=int(port)<=65535:
        raise SystemExit('Invalid server port')
    Server(('0.0.0.0',int(port)),Handler).serve_forever()

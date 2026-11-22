"""Temporary public status page; contains no accounts or transaction data."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import threading
import time

PAGE = b'''<!doctype html><html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lajur | Uji awal</title><style>
*{box-sizing:border-box}body{margin:0;background:#f5f6f3;color:#182822;font-family:system-ui,-apple-system,sans-serif}
main{min-height:100vh;display:grid;place-items:center;padding:24px}.card{width:min(100%,560px);background:white;border:1px solid #dce5df;border-radius:20px;padding:clamp(24px,6vw,48px);box-shadow:0 12px 32px #173b2d0d}
.brand{font-weight:800;font-size:1.25rem;letter-spacing:.02em;color:#155c42}.badge{display:inline-block;margin:30px 0 4px;border-radius:99px;background:#e6f2e9;color:#205d3e;padding:7px 12px;font-size:.82rem;font-weight:700}
h1{font-size:clamp(1.85rem,6vw,2.6rem);line-height:1.13;margin:14px 0}p{line-height:1.65;color:#4d6156}hr{border:0;border-top:1px solid #e5ebe7;margin:28px 0}.note{font-size:.9rem;margin-bottom:0}
</style></head><body><main><section class="card" aria-labelledby="title"><div class="brand">LAJUR</div>
<span class="badge">Uji awal</span><h1 id="title">Lajur sedang disiapkan.</h1>
<p>Halaman ini adalah tahap awal pengembangan aplikasi akuntansi Lajur.</p><hr>
<p class="note">Login dan pencatatan jurnal belum tersedia. Tidak ada transaksi atau data perusahaan pada halaman ini.</p>
</section></main></body></html>'''

class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'
    def log_message(self, *args): pass
    def _send(self, head=False):
        if self.path != '/':
            self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
        self.send_response(200)
        for k,v in (('Content-Type','text/html; charset=utf-8'),('Content-Length',str(len(PAGE))),
                    ('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),
                    ('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"),
                    ('Referrer-Policy','no-referrer')): self.send_header(k,v)
        self.end_headers()
        if not head:self.wfile.write(PAGE)
    def do_GET(self): self._send()
    def do_HEAD(self): self._send(True)
    def _deny(self): self.send_response(405); self.send_header('Allow','GET, HEAD'); self.send_header('Content-Length','0'); self.end_headers()
    do_POST=do_PUT=do_PATCH=do_DELETE=do_OPTIONS=_deny

class Server(HTTPServer):
    def get_request(self):
        sock, address=super().get_request();sock.settimeout(5);return sock,address

def main():
    value=os.environ.get('PORT','')
    if not value.isascii() or not value.isdigit() or not 1<=int(value)<=65535: raise SystemExit('PORT unavailable')
    # Enforce a one-hour ceiling even if a client keeps a request open.
    deadline=time.monotonic()+60*60
    timer=threading.Timer(60*60, lambda: os._exit(0))
    timer.daemon=True;timer.start()
    with Server(('0.0.0.0',int(value)),Handler) as server:
        server.timeout=1
        while time.monotonic()<deadline:server.handle_request()

if __name__=='__main__':main()

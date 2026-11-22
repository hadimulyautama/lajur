"""Temporary public status page; contains no accounts or transaction data."""
from datetime import datetime, timezone
import os
import socketserver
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

MAX_CONNECTIONS=1000
MAX_BYTES=2_000_000
MAX_HEADER_BYTES=8192

class Budget:
    def __init__(self): self.connections=0;self.bytes=0;self.stopped=False
    def accept(self):
        if self.stopped or self.connections>=MAX_CONNECTIONS:self.stopped=True;return False
        self.connections+=1
        return True
    def reserve(self, size):
        if self.stopped or size<0 or self.bytes+size>MAX_BYTES:self.stopped=True;return False
        self.bytes+=size
        return True

def response(status, body=b'', length=None):
    reason={200:'OK',400:'Bad Request',404:'Not Found',405:'Method Not Allowed'}[status]
    header=(f'HTTP/1.0 {status} {reason}\r\nContent-Length: {len(body) if length is None else length}\r\n'
            'Content-Type: text/html; charset=utf-8\r\nCache-Control: no-store\r\n'
            'X-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\n'
            "Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'\r\n"
            'Connection: close\r\n\r\n').encode('ascii')
    return header+body

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        if not self.server.budget.accept():return
        self.request.settimeout(5);data=b''
        try:
            while b'\r\n\r\n' not in data and len(data)<MAX_HEADER_BYTES:
                chunk=self.request.recv(min(2048,MAX_HEADER_BYTES-len(data)))
                if not chunk:break
                data+=chunk
            first=data.split(b'\r\n',1)[0].split(b' ')
            if b'\r\n\r\n' not in data or len(first)!=3 or first[2] not in (b'HTTP/1.0',b'HTTP/1.1'):
                out=response(400)
            elif first[0] not in (b'GET',b'HEAD'):out=response(405)
            elif first[1]!=b'/':out=response(404)
            elif first[0]==b'HEAD':out=response(200,length=len(PAGE))
            else:out=response(200,PAGE)
            if self.server.budget.reserve(len(out)):self.request.sendall(out)
        except (OSError,TimeoutError):pass

class Server(socketserver.TCPServer):
    allow_reuse_address=False
    def __init__(self,address):
        self.budget=Budget();super().__init__(address,Handler)

def lifetime(expiry, now):
    try:
        parsed=datetime.strptime(expiry,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
        if parsed.strftime('%Y-%m-%dT%H:%M:%SZ') != expiry:raise ValueError
        seconds=parsed.timestamp()-now
        if not 0<seconds<=86400:raise ValueError
        return min(seconds,3600)
    except (TypeError,ValueError,OverflowError):raise ValueError('expiry unavailable') from None

def main():
    value=os.environ.get('PORT','')
    if not value.isascii() or not value.isdigit() or not 1<=int(value)<=65535: raise SystemExit('PORT unavailable')
    try: duration=lifetime(os.environ.get('PREVIEW_EXPIRES_UTC'),time.time())
    except ValueError:raise SystemExit('expiry unavailable') from None
    # Enforce the earlier of the absolute deadline or one hour, even if a
    # client keeps a request open. No secrets or resources require cleanup.
    deadline=time.monotonic()+duration
    timer=threading.Timer(duration, lambda: os._exit(0))
    timer.daemon=True;timer.start()
    with Server(('0.0.0.0',int(value))) as server:
        server.timeout=1
        while time.monotonic()<deadline and not server.budget.stopped and server.budget.connections<MAX_CONNECTIONS:server.handle_request()

if __name__=='__main__':main()

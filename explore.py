"""Separate read-only synthetic exploration; not the hosted application."""
import mimetypes
import secrets
import sqlite3
import tempfile
import threading
from pathlib import Path
from lajur.db import initialize, connect, now, ROOT
from lajur.security import create_user, new_session
from lajur.web import Application

_ALLOWED = frozenset({'/', '/contacts', '/inventory', '/assets', '/documents', '/trade', '/reports', '/settings', '/accounts', '/products', '/budgets', '/bank', '/variants', '/quotas', '/contracts', '/configuration'})
_HELD = frozenset({'/approvals', '/billing-groups', '/providers', '/commissions', '/claims', '/catalog', '/live-profit', '/periods', '/master', '/notifications', '/templates', '/layouts', '/files', '/staging', '/companies', '/company/users', '/audit', '/scope', '/help'})
_SNAPSHOT = None
_LOCK = threading.Lock()
_STATIC = frozenset({'app.css','app.js','favicon.svg','manifest.webmanifest','lajur-icon-180.png','lajur-icon-192.png','lajur-icon-512.png','layouts.css','live-profit.js','billing-print.css','expense-print.css','bank-print.css','coa-print.css'})

def _response(start, status, body, extra=()):
    raw = body.encode('utf-8')
    start(status, [('Content-Type','text/html; charset=utf-8'),('Cache-Control','no-store'),('Content-Length',str(len(raw))),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; style-src 'self'; img-src 'self'; script-src 'self'; form-action 'none'; frame-ancestors 'none'")] + list(extra))
    return [raw]


def _new():
    directory = tempfile.TemporaryDirectory(prefix='lajur-explore-')
    path = Path(directory.name) / 'sandbox.sqlite3'
    initialize(path)
    c = connect(path)
    try:
        c.execute("INSERT INTO company VALUES(1,?,'IDR','AVERAGING',NULL,NULL,?)", ('Perusahaan Contoh',now()))
        from example_data import populate
        populate(c)
        actor = create_user(c,'demo@example.invalid','Peninjau Contoh',secrets.token_urlsafe(32),'viewer')
        token, _ = new_session(c,actor)
        c.execute("UPDATE sessions SET expires_at=4102444800")
    except BaseException:
        directory.cleanup()
        raise
    finally:
        c.close()
    return directory, path, token


def _readonly(path):
    source = sqlite3.connect('file:' + str(path) + '?mode=ro', uri=True, timeout=3)
    try:
        c = sqlite3.connect(':memory:', isolation_level=None)
        source.backup(c)
    finally:
        source.close()
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c


def application(environ, start):
    path = environ.get('PATH_INFO','')
    method = environ.get('REQUEST_METHOD','')
    if path == '/ready' and method == 'GET':
        global _SNAPSHOT
        with _LOCK:
            if _SNAPSHOT is None:
                try: _SNAPSHOT = _new()
                except Exception: return _response(start,'503 Service Unavailable','Mode jelajah belum siap.')
        return _response(start,'200 OK','Mode jelajah tersedia; tidak terhubung ke data nyata.')
    if method != 'GET':
        return _response(start,'405 Method Not Allowed','Operasi belum aktif dalam mode jelajah.', [('Allow','GET')])
    if len(environ.get('QUERY_STRING','')) > 512:
        return _response(start,'400 Bad Request','Permintaan terlalu panjang.')
    if path not in _ALLOWED and path not in _HELD and not path.startswith('/static/'):
        return _response(start,'404 Not Found','Halaman ini belum aktif dalam mode jelajah. <a href="/">Kembali ke Beranda</a>.')
    if path.startswith('/static/'):
        name = path.removeprefix('/static/')
        if name not in _STATIC:
            return _response(start,'404 Not Found','Tidak ditemukan.')
        pwa_assets = {'manifest.webmanifest','lajur-icon-180.png','lajur-icon-192.png','lajur-icon-512.png'}
        data = ((Path(__file__).resolve().parent / 'beta_static' / name) if name in pwa_assets else (ROOT / 'lajur' / 'static' / name)).read_bytes()
        content_type = ('application/manifest+json' if name == 'manifest.webmanifest'
                        else mimetypes.guess_type(name)[0] or 'application/octet-stream')
        start('200 OK',[('Content-Type',content_type),('Content-Length',str(len(data))),('Cache-Control','public, max-age=3600'),('X-Content-Type-Options','nosniff')])
        return [data]
    extra = []
    with _LOCK:
        if _SNAPSHOT is None:
            _SNAPSHOT = _new()
        _, db, token = _SNAPSHOT
        env = dict(environ)
        env.update(HTTP_HOST='localhost:8765', HTTP_COOKIE='lajur_session='+token,
                   **{'lajur.connection_factory': lambda: _readonly(db)})
        captured=[]
        def collect(status, headers, exc_info=None):
            captured.append((status,headers))
        if path in _HELD:
            from lajur import views, security
            c = _readonly(db)
            try:
                session = security.session(c, token)
                actor = c.execute('SELECT * FROM users WHERE id=? AND active=1', (session['user_id'],)).fetchone()
                page = views.layout(c, 'Belum aktif', '<section class="panel"><h1>Belum aktif</h1><p>Halaman ini belum tersedia dalam mode jelajah data contoh.</p></section>', actor, session['csrf'])
                raw = page.encode('utf-8')
                captured.append(('200 OK', [('Content-Type','text/html; charset=utf-8'), ('Cache-Control','no-store'), ('X-Content-Type-Options','nosniff')]))
            finally:
                c.close()
        else:
            raw = b''.join(Application(db)(env,collect))
    status, headers = captured[0]
    if any(k.lower() == 'set-cookie' for k,_ in headers):
        return _response(start,'503 Service Unavailable','Halaman belum tersedia dalam mode jelajah.',extra)
    if status.startswith('200') and any(k.lower() == 'content-type' and v.startswith('text/html') for k,v in headers):
        banner = ('<div role="note" style="padding:1rem;background:#fff3cd;color:#332600">'
                  'DATA CONTOH — mode jelajah baca saja. Perubahan, posting dan integrasi belum aktif. '
                  'Data contoh di-reset untuk setiap halaman dan tidak disimpan.</div>')
        raw = raw.replace(b'RUANG KERJA LOKAL', b'BETA DATA CONTOH')
        raw = raw.replace(b'</head>',b'<link rel="manifest" href="/static/manifest.webmanifest"><link rel="apple-touch-icon" href="/static/lajur-icon-180.png"></head>',1)
        raw = raw.replace(b'<body>',b'<body>'+banner.encode(),1)
        headers = [(k,v) for k,v in headers if k.lower() not in {'content-length','content-security-policy'}]
        headers.extend([('Content-Length',str(len(raw))),('Content-Security-Policy',"default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self'; script-src 'self'; connect-src 'self'; manifest-src 'self'; form-action 'none'; frame-ancestors 'none'")])
    start(status,headers+extra)
    return [raw]

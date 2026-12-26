"""Pilot staff login and nonposting drafts, backed only by PostgreSQL."""
from .list_paging import size as list_size,offset as list_offset,page as list_page,controls as list_controls
from .list_paging import STYLE as LIST_STYLE,SCRIPT as LIST_SCRIPT
from .tampilan_tanggal import tanggal_tampil
from .sidebar import NAVIGATION_SCRIPT, SIDEBAR_STYLE
from . import header_navigasi, pwa
from datetime import date, datetime, timedelta, timezone
import hashlib
import hmac
import os
from . import frontend_assets
import re
import secrets
from html import escape
from uuid import UUID, uuid4
from urllib.parse import urlencode

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
import psycopg
from psycopg.types.json import Jsonb
from . import db, sandi, identity_stream116
from .akun_console.business import masuk as console_masuk, sesi as console_sesi
from .akun_console.persistence import console
from .jurnal import JurnalTidakValid, validasi_baris

router = APIRouter()
# First page of a normal entry. Direct links never pass through these redirects.
HOME = '/beranda'
# New personal-device logins: one lifetime for the server row and both cookies.
SESSION_SECONDS = 30 * 24 * 60 * 60
TABLE_SCRIPT = """<script>(()=>{
  const update=()=>document.querySelectorAll('.table-wrap').forEach(wrap=>{
    if(!wrap.hasAttribute('tabindex'))wrap.setAttribute('tabindex','0');
    if(!wrap.hasAttribute('role'))wrap.setAttribute('role','region');
    if(!wrap.hasAttribute('aria-label'))wrap.setAttribute('aria-label',wrap.querySelector('caption')?.textContent||'Tabel data');
    let note=wrap.previousElementSibling;
    if(!note?.classList.contains('table-hint')){
      note=document.createElement('p');note.className='table-hint';note.textContent='Geser tabel ke samping untuk melihat seluruh kolom. Fokuskan tabel untuk menggulir dengan keyboard.';wrap.before(note);
    }
    note.hidden=wrap.scrollWidth<=wrap.clientWidth;
  });
  document.addEventListener('lajur:tables-updated',update);
  update();let pending=false;
  addEventListener('resize',()=>{if(!pending){pending=true;requestAnimationFrame(()=>{pending=false;update();});}});
  document.addEventListener('toggle',event=>{if(event.target.tagName==='DETAILS')update();},true);
})();</script>"""

_DUMMY = 'pbkdf2_sha256$310000$00000000000000000000000000000000$0000000000000000000000000000000000000000000000000000000000000000'


def _hash(value):
    return hashlib.sha256(value.encode('ascii')).hexdigest()


def _settings():
    host, key = os.environ.get('LAJUR_PUBLIC_HOST', ''), os.environ.get('LAJUR_CSRF_SECRET', '')
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.up\.railway\.app', host) or len(key) < 32:
        raise HTTPException(503, 'Layanan belum siap.')
    return host, key.encode('utf-8')


def _origin(request):
    host, _ = _settings()
    if request.headers.get('host') != host or request.headers.get('origin') != 'https://'+host:
        raise HTTPException(403, 'Permintaan tidak sah.')


def _login_token():
    _, key = _settings()
    nonce = secrets.token_urlsafe(32)
    return nonce+'.'+hmac.new(key, nonce.encode('ascii'), hashlib.sha256).hexdigest()


def _login_csrf(request, value):
    _origin(request)
    _, key = _settings()
    cookie = request.cookies.get('lajur_login_csrf', '')
    try:
        nonce, signature = cookie.split('.')
        expected = hmac.new(key, nonce.encode('ascii'), hashlib.sha256).hexdigest()
        valid = hmac.compare_digest(cookie, value) and hmac.compare_digest(signature, expected)
    except (ValueError, UnicodeError, TypeError):
        valid = False
    if not valid: raise HTTPException(403, 'Permintaan tidak sah.')


def _page(title, content, session, *, frontend_header=False):
    with db.identitas() as connection:
        active = connection.execute("SELECT c.nama,u.email,(SELECT count(*) FROM lajur.keanggotaan m JOIN lajur.perusahaan c ON c.id=m.perusahaan_id JOIN lajur.prinsipal p ON (p.pengguna_id,p.perusahaan_id)=(m.pengguna_id,m.perusahaan_id) WHERE m.pengguna_id=%s AND m.aktif AND c.aktif AND m.peran='admin') FROM lajur.perusahaan c JOIN lajur.keanggotaan m ON m.perusahaan_id=c.id JOIN lajur.prinsipal p ON (p.pengguna_id,p.perusahaan_id)=(m.pengguna_id,m.perusahaan_id) JOIN lajur.pengguna u ON u.id=m.pengguna_id WHERE m.pengguna_id=%s AND c.id=%s AND m.aktif AND c.aktif AND u.aktif AND m.peran='admin'", (session[0],session[0],session[1])).fetchone()
        eligible = (active[2],) if active is not None else None
    if active is None: raise HTTPException(403, 'Perusahaan tidak tersedia.')
    company_name = active[0]
    account_email = active[1] if len(active) > 1 else ""
    switch = '<a class="switch" href="/perusahaan">Ganti perusahaan</a>' if eligible and eligible[0] > 1 else ''
    from .kontak import enabled as kontak_enabled
    contact_nav = '<a href="/kontak">Kontak</a>' if kontak_enabled() else ''
    from .produk import enabled as produk_enabled
    product_nav = '<a href="/produk">Produk dan Satuan</a>' if produk_enabled() else ''
    from . import manufaktur_gate
    if manufaktur_gate.enabled(): product_nav += '<a href="/manufaktur">Manufaktur</a>'
    from .persediaan_gate import enabled as persediaan_enabled
    from . import aset_gate62
    # Konversi Produk is a tab of Manufaktur; its handlers also need Persediaan.
    sections = header_navigasi.manufacturing_sections(manufaktur_gate.enabled() and persediaan_enabled())
    # Tabs always sit below the same heading row; a React page updates that row itself.
    heading = header_navigasi.page_header(title) if sections or not frontend_header else ''
    if not frontend_header:
        heading += header_navigasi.SCRIPT
        # React purchase pages place these tabs inside their own guarded shell.
        sections += header_navigasi.purchase_sections()
    purchasing_visible = persediaan_enabled() or aset_gate62.enabled() or _posting_enabled()
    purchase_nav = '<a href="/pembelian">Pembelian</a>' if purchasing_visible else ''
    inventory_nav = ''
    if persediaan_enabled():inventory_nav+='<a href="/persediaan">Persediaan</a>'
    if aset_gate62.enabled():inventory_nav+='<a href="/aset-tetap">Aset Tetap</a>'
    journal_nav = '<a href="/jurnal-manual">Jurnal Manual</a>' if os.environ.get('LAJUR_JURNAL_MANUAL_ENABLED')=='1' else '<a href="/draf">Draf Jurnal</a>'
    from .pajak import enabled as pajak_enabled
    tax_nav = '<a href="/pajak">Katalog PPN</a>' if pajak_enabled() else ''
    from . import faktur_jasa_web
    expense_nav = '<a href="/biaya">Biaya</a>' if _posting_enabled() else ''
    from . import penawaran
    sales_nav = '<a href="'+('/penjualan' if faktur_jasa_web.enabled() else penawaran.BASE)+'">Penjualan</a>' if faktur_jasa_web.enabled() or penawaran.enabled() else ''
    ledger_nav = '<a href="/akun">Daftar Akun</a><a href="/kas-bank">Kas &amp; Bank</a>' if _posting_enabled() else '<span class="unavailable">Daftar Akun · belum aktif</span>'
    report_nav = '<span class="nav-title">Laporan</span><a href="/laporan">Semua Laporan</a>' if _posting_enabled() else ''
    settings_nav = '<span class="nav-title">Administrasi</span><a href="/pengaturan">Pengaturan</a>'
    from . import pembelian_gate, penjualan_barang_gate, dokumen_biaya_gate
    quick = []
    if _posting_enabled():
        quick.append(('Biaya', '/biaya/dokumen/baru' if dokumen_biaya_gate.enabled() else '/biaya/baru'))
    if faktur_jasa_web.enabled():
        quick.append(('Jual', (('Faktur Jasa', '/penjualan/baru'), ('Faktur Barang', '/penjualan/barang/baru')) if penjualan_barang_gate.configured() else '/penjualan/baru'))
    if pembelian_gate.writable(): quick.append(('Beli', '/pembelian/tagihan/baru'))
    if _posting_enabled(): quick.append(('Kas & Bank', '/kas-bank'))
    toolbar = header_navigasi.toolbar(company_name, account_email, switch, quick)
    return HTMLResponse('<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>'+escape(title)+' · Lajur</title>'+pwa.HEAD+header_navigasi.THEME_BOOT
        +'<style>'
        '*{box-sizing:border-box}body{margin:0;color:#1b3027;background:#f5f7f4;font:15px/1.55 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}'
        '.app{min-height:100vh;display:grid;grid-template-columns:240px minmax(0,1fr)}'
        '.unavailable{opacity:.75;font-size:13px}'
        '.table-hint{font-size:13px;color:#526457;margin:8px 0}.table-hint[hidden]{display:none}.workspace{min-width:0}.topbar{background:#fff;border-bottom:1px solid #e0e9e1;padding:19px 36px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}'
        '.company{font-weight:700;color:#213d31}.switch{font-size:13px;color:#245b44;text-decoration:underline}'
        '.badge{margin-left:auto;border-radius:999px;padding:4px 10px;background:#edf5ed;color:#315e43;font-size:12px;font-weight:650}'
        'main{max-width:1180px;margin:0 auto;padding:38px 36px 70px}h1{margin:0 0 7px;font-size:30px;letter-spacing:-.04em;line-height:1.2;color:#183a2e}'
        '.subtitle{color:#566c5e;margin:0 0 25px}.panel{background:#fff;border:1px solid #e0e9e1;border-radius:16px;padding:24px;margin:0 0 20px}'
        'h2{font-size:17px;color:#213d31;margin:0 0 16px}.table-wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;text-align:left}'
        'th,td{padding:12px;border-bottom:1px solid #e7eee8;vertical-align:top}th{font-size:12px;color:#50665a;font-weight:700}'
        'td a,main a{color:#245f47}main a.action{color:#fff}label{display:block;margin:14px 0 6px;color:#30483b;font-weight:650;font-size:13px}'
        'input:not([type=hidden]),select{display:block;width:100%;min-height:46px;border:1px solid #758b7d;border-radius:9px;padding:9px 12px;background:#fff;color:#172b25;font:inherit}'
        'button,.action{display:inline-block;min-height:44px;padding:10px 16px;border:0;border-radius:9px;background:#1d5947;color:#fff;font:inherit;font-weight:700;text-decoration:none;cursor:pointer}'
        'button:disabled{opacity:.55;cursor:not-allowed}input:focus-visible,select:focus-visible,button:focus-visible,a:focus-visible{outline:3px solid #28754e;outline-offset:3px}'
        '.muted,.empty{color:#53665b}.state{padding:22px 0}.form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 18px}.wide{grid-column:1/-1}'
        '@media(max-width:760px){.app{display:block}'
        '.topbar{padding:15px 20px}.badge{margin-left:0}main{padding:28px 18px 50px}.panel{padding:19px}.form-grid{display:block}h1{font-size:26px}}'
        +SIDEBAR_STYLE+'</style>'+LIST_STYLE+header_navigasi.STYLE+'</head><body><a class="skip-link" href="#main-content">Lewati menu, ke halaman</a><div class="app"><aside class="sidebar" id="sidebar-host"><div class="brand">Lajur</div><nav id="main-navigation" aria-label="Navigasi utama"><a href="/beranda">Beranda</a><span class="nav-title">Pembukuan</span>'
        +sales_nav+purchase_nav+expense_nav+ledger_nav+contact_nav+product_nav+inventory_nav+journal_nav+tax_nav+report_nav+settings_nav+'</nav></aside><dialog class="navigation-dialog" id="navigation-dialog" aria-modal="true" aria-labelledby="navigation-title"><header class="drawer-header"><h2 id="navigation-title">Menu Lajur</h2><button type="button" id="menu-close">Tutup menu</button></header><div class="drawer-navigation" id="drawer-navigation"></div></dialog><div class="workspace">'+toolbar+NAVIGATION_SCRIPT+'<main id="main-content" data-company="'+escape(str(session[1]),quote=True)+'" data-actor="'+escape(str(session[0]),quote=True)+'" tabindex="-1">'+heading+sections+content+'</main></div></div>'+(''if frontend_header else TABLE_SCRIPT+LIST_SCRIPT+frontend_assets.markup())+'</body></html>',
        headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin'})


def _stream_page(title, session, request, loader, scaffold='', *, fixed='', retry_query=None, keep_scaffold_on_error=False):
    # A plain progress paragraph is not a page framework; the clipped live
    # status below already announces loading without adding a visible block.
    progress = r'(?:<p(?: role="status")?>\s*Memuat[^<]*</p>|<section class="panel"(?: aria-busy="true")?>\s*(?:<h2>[^<]*</h2>\s*)?(?:<p(?: role="status")?>\s*Memuat[^<]*</p>|Memuat[^<]*)\s*</section>)'
    if re.fullmatch(r'\s*'+progress+r'\s*', scaffold):
        scaffold = ''
    from .list_paging import LIST_PATHS
    if request.url.path in LIST_PATHS and 'data-list-paging' not in scaffold:
        scaffold+=list_controls(request.url.path,list_page(),False,loading=True)
    marker = 'LAJUR_PRIVATE_STREAM_CONTENT_7fb92'
    page = _page(title, marker, session)
    prefix, suffix = page.body.decode('utf-8').split(marker, 1)
    query = getattr(request.url, 'query', '') if retry_query is None else retry_query
    retry_path = request.url.path + ('?' + query if query else '')
    def generate():
        yield prefix + fixed + frontend_assets.loading_status('loading-state')+'<div id="page-scaffold">'+scaffold+'</div>'
        try:
            # This scope ends before the next yield: no connection/context token
            # crosses a Starlette thread-pool step. Every check still reads DB.
            with identity_stream116.stream_reads():
                if _session(request)[:2] != session[:2]: raise ValueError('company changed')
                content = loader()
                with _principal(session):
                    pass
                if _session(request)[:2] != session[:2]: raise ValueError('company changed')
        except Exception:
            error_style = '#loading-state{display:none}' if keep_scaffold_on_error else '#loading-state,#page-scaffold{display:none}'
            yield '<style>'+error_style+'</style><section class="panel state" role="alert"><p>Data belum dapat ditampilkan. Periksa perusahaan dan coba lagi.</p><a href="'+escape(retry_path,quote=True)+'">Coba lagi</a></section>'+suffix
            return
        yield '<style>#loading-state,#page-scaffold{display:none}</style>'+content+suffix
    return StreamingResponse(generate(), media_type='text/html; charset=utf-8',
        headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin','X-Accel-Buffering':'no'})


def _hidden(value):
    return '<input type="hidden" name="csrf" value="'+escape(value,quote=True)+'">'


def _company_hidden(session):
    return '<input type="hidden" name="company" value="'+escape(str(session[1]),quote=True)+'">'


def _check_company(session, company):
    if session[1] is None:
        raise HTTPException(403, 'Pilih perusahaan terlebih dahulu.')
    if company != session[1]:
        raise HTTPException(409, 'Perusahaan telah berubah. Buka kembali halaman untuk melanjutkan.')


def _session(request):
    token = request.cookies.get('lajur_session', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{40,100}', token): raise HTTPException(401, 'Silakan masuk.')
    with identity_stream116.reader() as connection:
        row = connection.execute(identity_stream116.SESSION, (_hash(token),)).fetchone()
    # Access withdrawn in Console ends the session within five minutes.
    if row is None or not console_sesi.masih_berlaku(token, row[0]): raise HTTPException(401, 'Silakan masuk.')
    return row


def _csrf(request, session, value):
    _origin(request)
    cookie = request.cookies.get('lajur_csrf', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{40,100}', cookie) or not hmac.compare_digest(cookie, value) or not hmac.compare_digest(_hash(cookie), session[2]):
        raise HTTPException(403, 'Permintaan tidak sah.')


def _principal(session, *, read_snapshot=False, preview_snapshot=False):
    if read_snapshot and preview_snapshot:
        raise ValueError('Pilih satu batas transaksi baca.')
    actor, company, _ = session
    if company is None: raise HTTPException(403, 'Pilih perusahaan terlebih dahulu.')
    with identity_stream116.reader() as connection:
        row = connection.execute(identity_stream116.PRINCIPAL, (actor,company)).fetchone()
    if row is None: raise HTTPException(403, 'Akses draf tidak tersedia.')
    connection = db.perusahaan(row[0])
    try:
        if read_snapshot:
            connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        elif preview_snapshot:
            connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ WRITE')
        bound = connection.execute('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()').fetchone()
        if bound != (actor, company): raise HTTPException(403, 'Akses draf tidak tersedia.')
        if read_snapshot:
            from .read_snapshot95 import ReadSnapshot
            return ReadSnapshot(connection)
        return connection
    except BaseException:
        connection.close()
        raise


@router.get('/login', response_class=HTMLResponse)
def login_form(request: Request):
    try:
        session = _session(request)
    except HTTPException as error:
        if error.status_code != 401:
            raise
        return _login_page()
    available = False
    if session[1] is not None:
        with identity_stream116.reader() as connection:
            available = connection.execute(identity_stream116.PRINCIPAL, (session[0], session[1])).fetchone() is not None
    return RedirectResponse(HOME if available else '/perusahaan', status_code=303,
                            headers={'Cache-Control':'no-store'})


def _login_page(error='', *, email='', status=200):
    token = _login_token()
    response = HTMLResponse(
        '<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Masuk · Lajur</title>'+pwa.HEAD+
        '<style>'
        '*{box-sizing:border-box}html{min-height:100%;background:#f4f6f2}'
        'body{margin:0;min-height:100vh;min-height:100dvh;color:#172b25;'
        'font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;'
        'display:flex;flex-direction:column}'
        '.top{width:min(1180px,100%);margin:0 auto;padding:30px 48px;display:flex;align-items:center;gap:12px}'
        '.mark{width:35px;height:35px;border-radius:11px;background:#1d5947;display:grid;place-items:center;color:#fff;font-weight:750;font-size:18px}'
        '.wordmark{font-size:21px;font-weight:750;letter-spacing:-.05em}.tag{margin-left:auto;color:#52655a;font-size:13px;font-weight:550}'
        '.layout{width:min(1084px,100%);margin:auto;display:grid;grid-template-columns:1fr 440px;gap:84px;align-items:center;padding:46px 48px 80px}'
        '.intro{max-width:465px}.eyebrow{font-size:12px;letter-spacing:.13em;text-transform:uppercase;color:#477763;font-weight:750}'
        '.intro h2{font-size:clamp(38px,4.3vw,58px);line-height:1.08;letter-spacing:-.055em;margin:21px 0;color:#183a2e;font-weight:700}'
        '.intro p{color:#52665b;font-size:16px;line-height:1.7;max-width:370px;margin:0}'
        '.card{background:#fff;border:1px solid #e4ebe5;border-radius:22px;padding:40px;box-shadow:0 18px 55px rgba(24,58,46,.07)}'
        '.card h1{margin:0 0 9px;color:#183a2e;font-size:29px;letter-spacing:-.04em;line-height:1.2}'
        '.card .lead{margin:0 0 30px;color:#53665b;font-size:14px;line-height:1.6}'
        'label{display:block;font-size:13px;font-weight:650;color:#2b4339;margin:0 0 9px}'
        'input:not([type=hidden]){display:block;width:100%;height:50px;border:1px solid #758b7d;border-radius:10px;'
        'padding:0 14px;background:#fff;color:#172b25;font:inherit;font-size:16px;transition:border-color .15s,box-shadow .15s}'
        'input::placeholder{color:#596b60} .field{margin-bottom:21px}'
        'input:focus-visible,button:focus-visible{outline:3px solid #28754e;outline-offset:2px}'
        'input:focus{border-color:#438264}button{width:100%;min-height:50px;border:0;border-radius:10px;'
        'background:#1d5947;color:white;font:inherit;font-size:15px;font-weight:700;cursor:pointer;margin-top:5px}'
        'button:hover{background:#174b3c}.note{margin:24px 0 0;color:#52655a;font-size:12px;line-height:1.6;text-align:center}'
        '.footer{width:min(1180px,100%);margin:0 auto;padding:0 48px 26px;color:#596b60;font-size:12px}'
        '@media(max-width:880px){.top{padding:24px 22px}.tag{font-size:12px}.layout{display:block;padding:28px 20px 40px;max-width:510px}'
        '.intro{margin:0 2px 28px}.intro h2{font-size:36px;margin:13px 0 11px}.intro p{font-size:14px;line-height:1.6}'
        '.card{padding:30px 24px;border-radius:18px}.card h1{font-size:26px}.footer{padding:0 22px 22px}}'
        '@media(max-width:360px){.top{padding:20px 16px}.layout{padding:20px 14px 30px}.card{padding:26px 20px}.tag{font-size:11px}}'
        '</style></head><body>'
        '<header class="top"><span class="mark" aria-hidden="true">L</span><span class="wordmark">Lajur</span>'
        '<span class="tag">Ruang kerja akuntansi</span></header>'
        '<main class="layout"><section class="intro" aria-label="Tentang Lajur">'
        '<span class="eyebrow">Selamat datang di Lajur</span><h2>Keuangan lebih tertata, langkah lebih tenang.</h2>'
        '<p>Kelola pencatatan dan pantau aktivitas keuangan perusahaan dalam satu ruang kerja.</p></section>'
        '<section class="card" aria-labelledby="login-heading"><h1 id="login-heading">Masuk</h1>'
        '<p class="lead">Masukkan email dan kata sandi akun Anda.</p>'
        + (f'<p role="alert" tabindex="-1" autofocus style="color:#7b351b">{escape(error)}</p>' if error else '')
        + '<form method="post" action="/login">'+_hidden(token)+
        f'<div class="field"><label for="email">Email</label><input id="email" name="email" type="email" autocomplete="username" maxlength="254" value="{escape(email,quote=True)}" required></div>'
        '<div class="field"><label for="password">Kata sandi</label><input id="password" name="password" type="password" autocomplete="current-password" required></div>'
        '<button type="submit">Masuk ke Lajur</button></form>'
        '<p class="note">Gunakan akun yang telah diberikan kepada Anda.</p></section></main>'
        '<footer class="footer">Lajur · Data contoh</footer></body></html>',
        status_code=status, headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin'})
    response.set_cookie('lajur_login_csrf', token, secure=True, httponly=True, samesite='strict', max_age=600)
    return response


@router.post('/login')
async def login_submit(request: Request):
    # Bound actual bytes before URL decoding or password verification, including chunked requests.
    from urllib.parse import parse_qsl
    from starlette.concurrency import run_in_threadpool
    if request.headers.get('content-type','').partition(';')[0].strip().lower()!='application/x-www-form-urlencoded':
        raise HTTPException(415,'Format formulir tidak didukung.')
    body=bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>16384:
            raise HTTPException(413,'Formulir terlalu besar.')
        body.extend(chunk)
    try:
        pairs=parse_qsl(body.decode('ascii'),keep_blank_values=True,strict_parsing=True,errors='strict',max_num_fields=3)
        data=dict(pairs)
        if len(pairs)!=3 or set(data)!={'email','password','csrf'} or any(not value or '\x00' in value for value in data.values()):
            raise ValueError
    except (ValueError,UnicodeError):
        raise HTTPException(422,'Formulir masuk tidak valid.') from None
    return await run_in_threadpool(login,request,data['email'],data['password'],data['csrf'])


def login(request: Request, email: str, password: str, csrf: str):
    _login_csrf(request, csrf)
    normalized = email.strip().lower()
    if len(normalized) > 254: raise HTTPException(401, 'Email atau kata sandi tidak cocok.')
    accepted = False
    selected_company = None
    access = None
    refusal = (401, console_masuk.SALAH)
    with db.identitas() as connection:
        connection.execute('SELECT pg_catalog.pg_advisory_xact_lock(%s)', (714602983773,))
        connection.execute("DELETE FROM lajur.percobaan_login WHERE sejak < now() - interval '15 minutes'")
        email_hash = hashlib.sha256(normalized.encode('utf-8')).hexdigest()
        count = connection.execute('SELECT count(*) FROM lajur.percobaan_login').fetchone()[0]
        existing = connection.execute('SELECT jumlah FROM lajur.percobaan_login WHERE email_hash=%s', (email_hash,)).fetchone()
        if existing is not None or count < 10000:
            attempts = connection.execute('INSERT INTO lajur.percobaan_login(email_hash,jumlah,sejak) VALUES (%s,1,now()) ON CONFLICT(email_hash) DO UPDATE SET jumlah=lajur.percobaan_login.jumlah+1 RETURNING jumlah', (email_hash,)).fetchone()[0]
            row = connection.execute("SELECT u.id,u.sandi_hash FROM lajur.pengguna u WHERE lower(u.email)=lower(%s) AND u.aktif AND coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia'", (normalized,)).fetchone()
            accepted = attempts <= 5 and sandi.cocok(password, row[1] if row else _DUMMY) and row is not None
            if attempts <= 5 and console.aktif():
                # Console decides. The counter is committed first, so a slow answer
                # neither holds the shared sign-in lock nor loses an attempt.
                connection.commit()
                try:
                    access = console_masuk.periksa(str(row[0]) if row else None, password, accepted)
                    accepted = True
                except console_masuk.Tolak as error:
                    accepted, refusal = False, (error.status, error.pesan)
            if accepted:
                token, csrf_token = console_sesi.token(secrets.token_urlsafe(32), access), secrets.token_urlsafe(32)
                eligible = connection.execute("SELECT c.id FROM lajur.perusahaan c JOIN lajur.keanggotaan m ON m.perusahaan_id=c.id JOIN lajur.prinsipal p ON (p.pengguna_id,p.perusahaan_id)=(m.pengguna_id,m.perusahaan_id) WHERE m.pengguna_id=%s AND m.aktif AND c.aktif AND m.peran='admin' ORDER BY c.id LIMIT 2", (row[0],)).fetchall()
                selected_company = eligible[0][0] if len(eligible) == 1 else None
                connection.execute('INSERT INTO lajur.sesi(id_hash,pengguna_id,perusahaan_id,csrf_hash,berakhir_pada) VALUES (%s,%s,%s,%s,%s)',
                                   (_hash(token),row[0],selected_company,_hash(csrf_token),datetime.now(timezone.utc)+timedelta(seconds=SESSION_SECONDS)))
                connection.execute('DELETE FROM lajur.percobaan_login WHERE email_hash=%s', (email_hash,))
    if not accepted:
        from .pemulihan_web import wants_html
        if wants_html(request):
            return _login_page(refusal[1], email=normalized, status=refusal[0])
        raise HTTPException(refusal[0], 'Email atau kata sandi tidak cocok.' if refusal[0] == 401 else refusal[1])
    console_sesi.catat_berlaku(access)
    response = RedirectResponse(HOME if selected_company is not None else '/perusahaan', status_code=303)
    response.set_cookie('lajur_session',token,secure=True,httponly=True,samesite='strict',max_age=SESSION_SECONDS)
    response.set_cookie('lajur_csrf',csrf_token,secure=True,httponly=True,samesite='strict',max_age=SESSION_SECONDS)
    response.delete_cookie('lajur_login_csrf',secure=True,httponly=True,samesite='strict')
    return response


@router.get('/perusahaan', response_class=HTMLResponse)
def companies(request: Request):
    session = _session(request)
    with db.identitas() as connection:
        rows = connection.execute("SELECT c.id,c.nama,m.peran FROM lajur.perusahaan c JOIN lajur.keanggotaan m ON m.perusahaan_id=c.id JOIN lajur.prinsipal p ON (p.pengguna_id,p.perusahaan_id)=(m.pengguna_id,m.perusahaan_id) WHERE m.pengguna_id=%s AND m.aktif AND c.aktif AND m.peran='admin' ORDER BY c.nama", (session[0],)).fetchall()
    token = request.cookies.get('lajur_csrf', '')
    options = ''.join('<option value="'+escape(str(row[0]),quote=True)+'">'+escape(row[1])+' ('+escape(row[2])+')</option>' for row in rows)
    if rows:
        selection = ('<form method="post">'+_hidden(token)+
                     '<label for="company">Perusahaan</label><select id="company" name="company" required>'+options+
                     '</select><button class="primary" type="submit">Masuk ke perusahaan</button></form>')
    else:
        selection = '<p class="empty" role="status">Belum ada perusahaan yang tersedia untuk akun ini. Hubungi administrator untuk mendapatkan akses.</p>'
    return HTMLResponse(
        '<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Pilih perusahaan · Lajur</title>'+pwa.HEAD+
        '<style>'
        '*{box-sizing:border-box}html{min-height:100%;background:#f4f6f2}'
        'body{margin:0;min-height:100vh;min-height:100dvh;display:flex;flex-direction:column;color:#172b25;'
        'font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}'
        '.top{width:min(1180px,100%);margin:0 auto;padding:30px 48px;display:flex;align-items:center;gap:12px}'
        '.mark{width:35px;height:35px;border-radius:11px;background:#1d5947;display:grid;place-items:center;color:#fff;font-weight:750;font-size:18px}'
        '.wordmark{font-size:21px;font-weight:750;letter-spacing:-.05em}'
        'main{width:100%;margin:auto;padding:40px 20px 80px;display:flex;justify-content:center}'
        '.card{width:min(100%,480px);background:#fff;border:1px solid #e4ebe5;border-radius:22px;'
        'padding:40px;box-shadow:0 18px 55px rgba(24,58,46,.07)}'
        '.eyebrow{color:#477763;font-size:12px;font-weight:750;letter-spacing:.1em;text-transform:uppercase}'
        'h1{color:#183a2e;font-size:29px;letter-spacing:-.04em;line-height:1.2;margin:13px 0 9px}'
        '.lead{color:#53665b;font-size:14px;line-height:1.6;margin:0 0 29px}'
        'label{display:block;color:#2b4339;font-size:13px;font-weight:650;margin:0 0 9px}'
        'select{display:block;width:100%;min-height:50px;border:1px solid #758b7d;border-radius:10px;'
        'padding:0 14px;background:#fff;color:#172b25;font:inherit;font-size:16px}'
        'button{width:100%;min-height:50px;border-radius:10px;font:inherit;font-size:15px;font-weight:700;cursor:pointer}'
        '.primary{margin-top:23px;background:#1d5947;border:1px solid #1d5947;color:#fff}'
        '.primary:hover{background:#174b3c}.secondary{margin-top:12px;background:#fff;border:1px solid #758b7d;color:#245a46}'
        '.secondary:hover{background:#f2f6f3}select:focus-visible,button:focus-visible{outline:3px solid #28754e;outline-offset:2px}'
        '.empty{color:#53665b;font-size:14px;line-height:1.6;margin:0 0 14px}'
        '.footer{width:min(1180px,100%);margin:0 auto;padding:0 48px 26px;color:#596b60;font-size:12px}'
        '@media(max-width:600px){.top{padding:24px 22px}main{padding:26px 20px 40px}.card{padding:30px 24px;border-radius:18px}'
        'h1{font-size:26px}.footer{padding:0 22px 22px}}'
        '@media(max-width:360px){.top{padding:20px 16px}main{padding:20px 14px 30px}.card{padding:26px 20px}}'
        '</style></head><body><header class="top"><span class="mark" aria-hidden="true">L</span>'
        '<span class="wordmark">Lajur</span></header><main><section class="card" aria-labelledby="choose-heading">'
        '<span class="eyebrow">Ruang kerja Anda</span><h1 id="choose-heading">Pilih perusahaan</h1>'
        '<p class="lead">Pilih perusahaan yang ingin Anda kelola.</p>'+selection+
        '<form action="/logout" method="post">'+_hidden(token)+'<button class="secondary" type="submit">Keluar</button></form>'
        '</section></main><footer class="footer">Lajur · Data contoh</footer></body></html>',
        headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin'})


@router.post('/perusahaan')
def select_company(request: Request, company: UUID = Form(...), csrf: str = Form(...)):
    session = _session(request); _csrf(request, session, csrf)
    token = request.cookies['lajur_session']
    with db.identitas() as connection:
        row = connection.execute('UPDATE lajur.sesi SET perusahaan_id=%s WHERE id_hash=%s AND EXISTS (SELECT 1 FROM lajur.keanggotaan m JOIN lajur.perusahaan c ON c.id=m.perusahaan_id WHERE m.pengguna_id=%s AND m.perusahaan_id=%s AND m.aktif AND c.aktif AND m.peran=\'admin\' AND EXISTS (SELECT 1 FROM lajur.prinsipal p WHERE p.pengguna_id=m.pengguna_id AND p.perusahaan_id=m.perusahaan_id)) RETURNING id_hash', (company,_hash(token),session[0],company)).fetchone()
        if row is None: raise HTTPException(403, 'Perusahaan tidak tersedia.')
    return RedirectResponse(HOME,status_code=303)


@router.get('/keluar', response_class=HTMLResponse)
def logout_confirm(request: Request):
    session = _session(request)
    back = '/draf' if session[1] is not None else '/perusahaan'
    from .pemulihan_web import page
    actions=('<form action="/logout" method="post">'+_hidden(request.cookies.get('lajur_csrf',''))
             +f'<button type="submit">Keluar</button></form><a href="{back}">Tetap di Lajur</a>')
    return page('Keluar dari Lajur?','Sesi ini akan berakhir. Perubahan yang belum disimpan tidak ikut tersimpan.',actions)


@router.post('/logout')
def logout(request: Request, csrf: str = Form(...)):
    session = _session(request); _csrf(request, session, csrf)
    with db.identitas() as connection:
        connection.execute('DELETE FROM lajur.sesi WHERE id_hash=%s', (_hash(request.cookies['lajur_session']),))
    response = RedirectResponse('/login',status_code=303)
    for name in ('lajur_session','lajur_csrf'): response.delete_cookie(name,secure=True,httponly=True,samesite='strict')
    return response


@router.get('/draf', response_class=HTMLResponse)
def drafts(request: Request):
    session = _session(request)
    from .jurnal_umum_gate import configured as manual_enabled
    if manual_enabled():return RedirectResponse('/jurnal-manual',status_code=303)
    def load():
        with _principal(session) as connection:
            accounts = connection.execute('SELECT kode,nama FROM lajur.rekening WHERE aktif ORDER BY kode LIMIT 200').fetchall()
            if _posting_enabled():
                rows = connection.execute('''SELECT d.id,d.keterangan,d.revisi,j.id IS NOT NULL
                    FROM lajur.draf d LEFT JOIN lajur.jurnal j
                    ON (j.perusahaan_id,j.draf_id)=(d.perusahaan_id,d.id)
                    WHERE d.diarsipkan_pada IS NULL ORDER BY d.diperbarui_pada DESC LIMIT 100''').fetchall()
            else:
                rows = connection.execute('SELECT id,keterangan,revisi,false FROM lajur.draf WHERE diarsipkan_pada IS NULL ORDER BY diperbarui_pada DESC LIMIT 100').fetchall()
        options = ''.join('<option value="'+escape(code,quote=True)+'">'+escape(code+' — '+name)+'</option>' for code,name in accounts)
        listing = ''.join('<tr><td><a href="/draf/'+str(row[0])+'">'+escape(row[1] or 'Tanpa keterangan')+'</a></td><td>'+str(row[2])+'</td><td>'+('Sudah diposting' if row[3] else 'Belum diposting')+'</td></tr>' for row in rows)
        listing = '<div class="table-wrap"><table><thead><tr><th>Keterangan</th><th>Revisi</th><th>Status</th></tr></thead><tbody>'+(listing if rows else '<tr><td colspan="3" class="empty">Belum ada draf jurnal.</td></tr>')+'</tbody></table></div>'
        token = request.cookies.get('lajur_csrf','')
        disabled = ' disabled' if len(accounts) < 2 else ''
        note = '<p class="empty">Tambahkan sedikitnya dua akun aktif untuk membuat draf.</p>' if disabled else ''
        form = ('<form method="post">'+_hidden(token)+_company_hidden(session)+'<div class="form-grid">'
                '<div class="wide"><label for="desc">Keterangan</label><input id="desc" name="description" maxlength="500" required'+disabled+'></div>'
                '<div><label for="debit">Akun debit</label><select id="debit" name="debit_account"'+disabled+'>'+options+'</select></div>'
                '<div><label for="credit">Akun kredit</label><select id="credit" name="credit_account"'+disabled+'>'+options+'</select></div>'
                '<div class="wide"><label for="amount">Jumlah</label><input id="amount" name="amount" inputmode="decimal" required'+disabled+'></div>'
                '</div><p><button'+disabled+'>Simpan draf</button></p></form>')
        return '<p class="subtitle">Draf belum diposting dan tidak mengubah saldo.</p><section class="panel"><h2>Draf terbaru</h2>'+listing+'</section><section class="panel"><h2>Buat draf jurnal</h2>'+note+form+'</section>'
    scaffold = ('<p class="subtitle">Draf belum diposting dan tidak mengubah saldo.</p>'
                '<section class="panel"><h2>Draf terbaru</h2><div class="table-wrap"><table><thead><tr>'
                '<th>Keterangan</th><th>Revisi</th><th>Status</th></tr></thead><tbody></tbody></table></div></section>'
                '<section class="panel"><h2>Buat draf jurnal</h2><div class="form-grid">'
                '<div class="wide"><label for="loading-desc">Keterangan</label><input id="loading-desc" disabled></div>'
                '<div><label for="loading-debit">Akun debit</label><select id="loading-debit" disabled></select></div>'
                '<div><label for="loading-credit">Akun kredit</label><select id="loading-credit" disabled></select></div>'
                '<div class="wide"><label for="loading-amount">Jumlah</label><input id="loading-amount" disabled></div>'
                '</div><p><button disabled>Simpan draf</button></p></section>')
    return _stream_page('Draf Jurnal', session, request, load, scaffold)

@router.post('/draf')
def create_draft(request: Request, description: str = Form(...), debit_account: str = Form(...), credit_account: str = Form(...), amount: str = Form(...), company: UUID = Form(...), csrf: str = Form(...)):
    session = _session(request); _csrf(request, session, csrf)
    _check_company(session, company)
    try:
        if not description.strip() or len(description)>500: raise JurnalTidakValid('Keterangan tidak valid.')
        lines = validasi_baris([{'akun':debit_account,'debit':amount,'kredit':'0'},{'akun':credit_account,'debit':'0','kredit':amount}])
        if debit_account == credit_account: raise JurnalTidakValid('Pilih dua akun berbeda.')
        ident = uuid4()
        with _principal(session) as connection:
            rows = connection.execute('SELECT kode FROM lajur.rekening WHERE aktif AND kode=ANY(%s)', ([line.akun for line in lines],)).fetchall()
            if {row[0] for row in rows} != {line.akun for line in lines}: raise JurnalTidakValid('Akun tidak tersedia.')
            payload = [{'akun':line.akun,'debit':line.debit,'kredit':line.kredit} for line in lines]
            connection.execute('INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES (%s,%s,%s,%s,%s)', (ident,session[1],session[0],description.strip(),Jsonb(payload)))
    except JurnalTidakValid as error:
        raise HTTPException(422, str(error)) from None
    return RedirectResponse('/draf/'+str(ident),status_code=303)


def _posting_enabled():
    return os.environ.get('LAJUR_POSTING_ENABLED', '') == '1'


@router.get('/draf/{draft_id}', response_class=HTMLResponse)
def draft_detail(request: Request, draft_id: UUID):
    session = _session(request)
    from .jurnal_umum_gate import configured as manual_enabled
    if manual_enabled():return RedirectResponse('/jurnal-manual/draf/'+str(draft_id),status_code=303)
    with _principal(session) as connection:
        row = connection.execute('SELECT keterangan,baris,revisi FROM lajur.draf WHERE id=%s AND diarsipkan_pada IS NULL', (draft_id,)).fetchone()
        posted = None
        if row is not None and _posting_enabled():
            posted = connection.execute('SELECT id FROM lajur.jurnal WHERE draf_id=%s', (draft_id,)).fetchone()
    if row is None: raise HTTPException(404, 'Draf tidak tersedia.')
    lines = ''.join('<li>'+escape(str(line['akun']))+': debit '+str(line['debit'])+' sen, kredit '+str(line['kredit'])+' sen</li>' for line in row[1])
    if posted:
        action = '<p>Sudah diposting.</p><a href="/jurnal/'+str(posted[0])+'">Lihat jurnal</a>'
    elif _posting_enabled():
        token = request.cookies.get('lajur_csrf','')
        action = ('<p>Belum diposting. Pastikan tanggal dan nilai sudah benar.</p>'
                  '<form method="post" action="/draf/'+str(draft_id)+'/posting">'+_hidden(token)+_company_hidden(session)+
                  '<input type="hidden" name="revision" value="'+str(row[2])+'">'
                  '<input type="hidden" name="request_key" value="'+str(uuid4())+'">'
                  '<label>Tanggal jurnal<input type="date" name="posting_date" required></label>'
                  '<button>Posting jurnal</button> <a href="/draf">Batal</a></form>')
    else:
        action = '<p>Belum diposting. Posting belum tersedia.</p>'
    return _page('Draf jurnal', '<p>'+escape(row[0])+'</p><ul>'+lines+'</ul><p>Revisi '+str(row[2])+'</p>'+action, session)


@router.post('/draf/{draft_id}/posting')
def post_draft(request: Request, draft_id: UUID, revision: int = Form(...),
               posting_date: str = Form(...), request_key: UUID = Form(...), company: UUID = Form(...), csrf: str = Form(...)):
    if not _posting_enabled(): raise HTTPException(404, 'Tidak tersedia.')
    session = _session(request)
    _csrf(request, session, csrf)
    _check_company(session, company)
    if revision < 1: raise HTTPException(422, 'Revisi tidak valid.')
    from .isian_tanggal import parse as parse_posting_date
    from .jurnal_umum_gate import configured as manual_enabled
    original_date=posting_date
    def show_error(message,code):
        if not manual_enabled():raise HTTPException(code,message)
        from . import jurnal_umum as manual,jurnal_umum_tampilan as manual_view
        from .persediaan_forms import response_page
        with _principal(session,read_snapshot=True) as c:row=manual.legacy(c,draft_id)
        if not row:raise HTTPException(404,'Jurnal tidak tersedia di perusahaan ini.')
        if row.get('manual_root'):return RedirectResponse('/jurnal-manual/'+str(row['manual_root']),status_code=303)
        if revision!=row['revisi']:message='Draf telah berubah. Buka ulang detail sebelum memposting.'
        return response_page('Detail Jurnal Manual',manual_view.legacy_detail(row,csrf=csrf,company=str(company),posting_enabled=True,error=message,posting_date=original_date,request_key=request_key,revision=revision),session,status_code=code,request=request)
    try: posting_date=parse_posting_date(posting_date)
    except ValueError:return show_error('Isi Tanggal Transaksi dengan format tanggal-bulan-tahun.',422)
    try:
        with _principal(session) as connection:
            result = connection.execute('SELECT lajur.posting_draf(%s,%s,%s,%s)',
                                        (draft_id,revision,posting_date,request_key)).fetchone()
            if result != (draft_id,): raise ValueError('Posting unavailable')
    except psycopg.Error:
        return show_error('Posting belum berhasil dipastikan. Periksa status jurnal dan tanggal/periode sebelum mencoba lagi. Identitas permintaan tetap sama.',409)
    target=('/jurnal-manual/draf/' if manual_enabled() else '/jurnal/')+str(draft_id)
    return RedirectResponse(target,status_code=303)


@router.get('/jurnal/{journal_id}', response_class=HTMLResponse)
def journal_detail(request: Request, journal_id: UUID):
    if not _posting_enabled(): raise HTTPException(404, 'Tidak tersedia.')
    session = _session(request)
    from .jurnal_umum_gate import configured as manual_enabled
    if manual_enabled():
        from . import jurnal_umum as manual,jurnal_umum_tampilan as manual_view
        from .persediaan_forms import response_page
        with _principal(session,read_snapshot=True) as c:row=manual.canonical(c,journal_id)
        if not row:raise HTTPException(404,'Jurnal tidak tersedia di perusahaan ini.')
        return response_page('Detail Jurnal',manual_view.legacy_detail(row,csrf='',company=str(session[1]),posting_enabled=False),session,request=request)
    with _principal(session) as connection:
        row = connection.execute('SELECT tanggal,keterangan FROM lajur.jurnal WHERE id=%s', (journal_id,)).fetchone()
        lines = connection.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan', (journal_id,)).fetchall() if row else []
    if row is None: raise HTTPException(404, 'Jurnal tidak tersedia.')
    result = ''.join('<li>'+escape(account)+': debit '+str(debit)+' sen, kredit '+str(credit)+' sen</li>' for account,debit,credit in lines)
    return _page('Jurnal terposting', '<style>.journal-description{min-inline-size:0;max-inline-size:100%;white-space:normal;overflow-wrap:anywhere}</style><p class="journal-description">'+escape(tanggal_tampil(row[0]))+' · '+escape(row[1])+'</p><ul>'+result+'</ul>', session)


@router.get('/buku-besar', response_class=HTMLResponse)
def ledger(request: Request):
    from .buku_besar_web import enabled as ledger_enabled,ledger_report
    if ledger_enabled():return ledger_report(request)
    if not _posting_enabled(): raise HTTPException(404, 'Tidak tersedia.')
    session = _session(request)
    def load():
        with _principal(session) as connection:
            rows = connection.execute('SELECT akun,sum(debit),sum(kredit) FROM lajur.baris_jurnal GROUP BY akun ORDER BY akun LIMIT '+str(list_size()+1)+' OFFSET '+str(list_offset(list_page()))).fetchall()
        listing = ''.join('<tr><td>'+escape(account)+'</td><td>'+str(debit)+'</td><td>'+str(credit)+'</td></tr>' for account,debit,credit in rows[:list_size()])
        table = '<div class="table-wrap"><table><thead><tr><th>Akun</th><th>Debit (sen)</th><th>Kredit (sen)</th></tr></thead><tbody>'+(listing if rows else '<tr><td colspan="3" class="empty">Belum ada jurnal yang diposting.</td></tr>')+'</tbody></table></div>'
        return '<p class="subtitle">Ringkasan dari jurnal yang sudah diposting.</p><section class="panel"><h2>Saldo per akun</h2>'+table+list_controls('/buku-besar',list_page(),len(rows)>list_size(),count=len(rows))+'</section>'
    scaffold = ('<p class="subtitle">Ringkasan dari jurnal yang sudah diposting.</p><section class="panel">'
                '<h2>Saldo per akun</h2><div class="table-wrap"><table><thead><tr><th>Akun</th>'
                '<th>Debit (sen)</th><th>Kredit (sen)</th></tr></thead><tbody></tbody></table></div></section>')
    return _stream_page('Buku Besar', session, request, load, scaffold)

_KATEGORI = ('aset', 'liabilitas', 'ekuitas', 'pendapatan', 'beban')


def _akun_form(token, accounts, company, item=None):
    old = item or ('', '', 'aset', 'debit', None, True)
    def options(values, selected):
        return ''.join('<option value="'+escape(str(v),quote=True)+'"'+(' selected' if v == selected else '')+'>'+escape(str(label))+'</option>' for v,label in values)
    parents = [('', 'Tanpa akun induk')] + [(r[0], r[0]+' — '+r[1]) for r in accounts if r[0] != old[0]]
    code = '<input name="kode" value="'+escape(old[0],quote=True)+'" required>' if item is None else '<p>Kode: '+escape(old[0])+'</p>'
    return ('<form method="post">'+_hidden(token)+_company_hidden((None,company))+'<label>Kode'+code+'</label>'
        '<label>Nama<input name="nama" value="'+escape(old[1],quote=True)+'" required></label>'
        '<label>Kategori<select name="kategori">'+options([(x,x.title()) for x in _KATEGORI],old[2])+'</select></label>'
        '<label>Saldo normal<select name="normal">'+options([('debit','Debit'),('kredit','Kredit')],old[3])+'</select></label>'
        '<label>Sub akun dari<select name="induk">'+options(parents,old[4] or '')+'</select></label>'
        + ('<label>Status<select name="aktif">'+options([('1','Aktif'),('0','Nonaktif')], '1' if old[5] else '0')+'</select></label>' if item else '')
        + '<button>Simpan</button><a href="/akun">Batal</a></form>')


@router.get('/akun', response_class=HTMLResponse)
def daftar_akun(request: Request):
    if not _posting_enabled(): raise HTTPException(404)
    session = _session(request)
    from . import daftar_transaksi_mobile as mobile
    def load():
        with _principal(session) as connection:
            rows = connection.execute('SELECT kode,nama,kategori,saldo_normal,induk_kode,aktif FROM lajur.rekening ORDER BY kode LIMIT '+str(list_size()+1)+' OFFSET '+str(list_offset(list_page()))).fetchall()
        token = request.cookies.get('lajur_csrf', '')
        awal = ('<form method="post" action="/akun/awal">'+_hidden(token)+_company_hidden(session)+'<button>Gunakan daftar akun awal</button></form>') if not rows and list_page()==1 else ''
        entries=''
        for r in rows[:list_size()]:
            actions='<a href="/akun/'+escape(r[0],quote=True)+'/ubah">Ubah</a>'+('<br><a href="/buku-besar?'+escape(urlencode(dict(akun=r[0],mode='expanded')),quote=True)+'">Buku Besar</a>'if os.environ.get('LAJUR_BUKU_BESAR_ENABLED')=='1'else'')
            cells=[escape(r[0]),escape(r[1])+(' <span class="muted">· subakun '+escape(r[4])+'</span>'if r[4]else''),escape(r[2]),'Aktif'if r[5]else'Nonaktif',(actions,{'data-mobile-actions':'1'})]
            entries+=mobile.row(cells,day=None,url='',row_key='akun:'+r[0],number=r[0],party=r[1],amount='',status='Aktif'if r[5]else'Nonaktif',status_kind='success'if r[5]else'neutral',marker=r[2]+' · Saldo normal '+r[3],balance='Subakun '+r[4]if r[4]else'')
        table = mobile.STYLE+'<div class="table-wrap"><table data-transaction-list data-list-primary><thead><tr><th>Kode</th><th>Nama akun</th><th>Kategori</th><th>Status</th><th>Aksi</th></tr></thead><tbody>'+(entries if rows else '<tr><td colspan="5" class="empty">Belum ada akun. Gunakan daftar awal atau tambah akun.</td></tr>')+'</tbody></table></div>'+mobile.SCRIPT
        return '<p class="subtitle">Kelola akun dan subakun perusahaan.</p><p><a class="action" href="/akun/baru">Tambah akun</a></p><section class="panel"><h2>Daftar akun</h2>'+table+list_controls('/akun',list_page(),len(rows)>list_size(),count=len(rows))+awal+'</section>'
    scaffold = ('<p class="subtitle">Kelola akun dan subakun perusahaan.</p><p><button disabled>Tambah akun</button></p>'
                '<section class="panel"><h2>Daftar akun</h2><div class="table-wrap"><table><thead><tr>'
                '<th>Kode</th><th>Nama akun</th><th>Kategori</th><th>Status</th><th>Aksi</th>'
                '</tr></thead><tbody></tbody></table></div><p><button disabled>Gunakan daftar akun awal</button></p></section>')
    return _stream_page('Daftar Akun', session, request, load, scaffold)

@router.post('/akun/awal')
def akun_awal(request: Request, company: UUID = Form(...), csrf: str = Form(...)):
    if not _posting_enabled(): raise HTTPException(404)
    session = _session(request); _csrf(request, session, csrf)
    _check_company(session, company)
    try:
        with _principal(session) as connection:
            connection.execute('SELECT lajur.siapkan_akun_awal()')
    except psycopg.Error:
        raise HTTPException(409, 'Daftar akun awal tidak dapat dibuat.')
    return RedirectResponse('/akun', status_code=303)


@router.get('/akun/baru', response_class=HTMLResponse)
def akun_baru_form(request: Request):
    if not _posting_enabled(): raise HTTPException(404)
    session = _session(request)
    with _principal(session) as connection:
        rows = connection.execute('SELECT kode,nama FROM lajur.rekening WHERE aktif ORDER BY kode LIMIT 500').fetchall()
    return _page('Tambah Akun', _akun_form(request.cookies.get('lajur_csrf',''), rows, session[1]), session)


@router.post('/akun/baru')
def akun_baru(request: Request, kode: str = Form(...), nama: str = Form(...),
              kategori: str = Form(...), normal: str = Form(...), induk: str = Form(''), company: UUID = Form(...), csrf: str = Form(...)):
    if not _posting_enabled(): raise HTTPException(404)
    session = _session(request); _csrf(request, session, csrf)
    _check_company(session, company)
    try:
        with _principal(session) as connection:
            connection.execute('SELECT lajur.buat_rekening(%s,%s,%s,%s,%s)', (kode,nama,kategori,normal,induk or None))
    except psycopg.Error:
        raise HTTPException(409, 'Akun tidak dapat disimpan. Periksa kode, kategori dan akun induk.')
    return RedirectResponse('/akun', status_code=303)


@router.get('/akun/{kode}/ubah', response_class=HTMLResponse)
def akun_ubah_form(request: Request, kode: str):
    if not _posting_enabled(): raise HTTPException(404)
    session = _session(request)
    with _principal(session) as connection:
        item = connection.execute('SELECT kode,nama,kategori,saldo_normal,induk_kode,aktif FROM lajur.rekening WHERE kode=%s', (kode,)).fetchone()
        rows = connection.execute('SELECT kode,nama FROM lajur.rekening WHERE aktif ORDER BY kode LIMIT 500').fetchall()
    if item is None: raise HTTPException(404)
    return _page('Ubah Akun', _akun_form(request.cookies.get('lajur_csrf',''), rows, session[1], item), session)


@router.post('/akun/{kode}/ubah')
def akun_ubah(request: Request, kode: str, nama: str = Form(...), kategori: str = Form(...),
              normal: str = Form(...), induk: str = Form(''), aktif: str = Form(...), company: UUID = Form(...), csrf: str = Form(...)):
    if not _posting_enabled(): raise HTTPException(404)
    session = _session(request); _csrf(request, session, csrf)
    _check_company(session, company)
    if aktif not in ('0','1'): raise HTTPException(422)
    try:
        with _principal(session) as connection:
            connection.execute('SELECT lajur.ubah_rekening(%s,%s,%s,%s,%s,%s)', (kode,nama,kategori,normal,induk or None,aktif == '1'))
    except psycopg.Error:
        raise HTTPException(409, 'Perubahan tidak dapat disimpan. Periksa kategori dan akun induk.')
    return RedirectResponse('/akun', status_code=303)

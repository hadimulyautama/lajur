"""Editor draf untuk pengujian. Router ini belum dipasang di aplikasi Beta."""
from datetime import date
from html import escape
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from . import biaya_terutang, kas_bank, web
from .dokumen_biaya import DokumenTidakValid
from .dokumen_biaya_form import MAX_BODY, ROW_ACTION, baca_form, form_workspace, susun_item

router = APIRouter()
URL = '/biaya/dokumen'


def _ref(request):
    session = web._session(request)
    if session[1] is None:
        raise HTTPException(403, 'Pilih perusahaan terlebih dahulu.')
    return session


def _draft(conn, ident):
    return conn.execute("""SELECT nomor,tanggal,referensi,item,revisi
                           FROM lajur.draf_dokumen_biaya WHERE id=%s""", (ident,)).fetchone()


def _choices(conn, values, q):
    selected = []
    for item in values.get('items') or ():
        try:
            selected.append(UUID(item.get('penerima', '')))
        except (ValueError, AttributeError, TypeError):
            pass
    contacts = conn.execute("""
        SELECT id::text,nama FROM lajur.kontak WHERE
            (aktif AND strpos(lower(nama),lower(%s))>0)
            OR id=ANY(%s::uuid[])
        ORDER BY (id=ANY(%s::uuid[])) DESC, lower(nama),id LIMIT 80
    """, (q, selected, selected)).fetchall()
    accounts = conn.execute(kas_bank.PILIHAN).fetchall()
    tax = conn.execute("""
        SELECT v.id::text,p.kode||' · '||p.nama||' · '||v.mulai::text
        FROM lajur.pajak p JOIN lajur.versi_pajak v
          ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
        WHERE p.arah='beli' AND p.aktif AND v.perlakuan IN ('terutang','nol')
              AND v.metode IN ('umum','nilai_lain')
        ORDER BY p.kode,v.mulai DESC,v.id LIMIT 80
    """).fetchall()
    return {'penerima': contacts, 'akun_beban': [(code,name) for code,name,kind in accounts if kind=='beban'],
            'akun_kas': [(code,name) for code,name,kind in accounts if kind=='aset'], 'pajak': tax}


def _hidden(key, value):
    return f'<input type="hidden" name="{key}" value="{escape(str(value), quote=True)}">'


def _ui(request, session, ident, revision, key, values, choices=None, *, focus=None, error='', q=''):
    enabled = choices is not None
    contact_search = (
        '<label>Cari penerima<input name="q" type="search" maxlength="100" value="' + escape(q, quote=True)
        + '"></label><button type="submit" name="aksi" value="cari" formnovalidate>Cari penerima</button>')
    alert = f'<p role="alert" tabindex="-1" autofocus>{escape(error)}</p>' if error else ''
    return ('<style>.biaya-editor fieldset{min-width:0}.biaya-editor .biaya-item{border:1px solid #ccdcd3;'
            'border-radius:12px;margin:10px 0;padding:10px 14px 14px}.biaya-item-actions{display:flex;gap:8px;flex-wrap:wrap}'
            '.biaya-item-actions button{background:#eef5ef;color:#22513e}.biaya-editor legend{font-weight:700}</style>'
            '<p><a href="/biaya">Kembali ke Biaya</a></p>'
            '<p class="subtitle">Draf belum memengaruhi jurnal, saldo rekening, atau utang.</p>' + alert
            + f'<form class="biaya-editor" method="post" action="{URL}/{ident}">'
            + web._hidden(request.cookies.get('lajur_csrf','')) + web._company_hidden(session)
            + _hidden('request_key',key) + _hidden('revisi',revision)
            + ('<fieldset>' if enabled else '<fieldset disabled>')
            + '<div class="panel"><button type="submit" name="aksi" value="periksa">Periksa isian</button>'
            + contact_search + '</div>' + form_workspace(values, choices or {}, focus=focus)
            + '<button type="submit" name="aksi" value="simpan">Simpan draf</button></fieldset></form>')


@router.get(URL + '/baru')
def baru(request: Request):
    _ref(request)
    return RedirectResponse(f'{URL}/{uuid4()}?baru=1', status_code=303)


@router.get(URL + '/{ident}')
def buka(request: Request, ident: UUID, baru: str = ''):
    session = _ref(request)
    key = uuid4()
    defaults = {'nomor':'', 'tanggal':biaya_terutang.hari_ini().isoformat(), 'referensi':'', 'items':[{}]}

    def load():
        with web._principal(session, read_snapshot=True) as conn:
            row = _draft(conn, ident)
            if row is None and baru != '1':
                return '<p role="alert">Draf tidak tersedia di perusahaan aktif.</p>'
            if row is None:
                values, revision = defaults, 0
            else:
                values, revision = dict(nomor=row[0], tanggal=row[1].isoformat(), referensi=row[2], items=row[3]), row[4]
            choices = _choices(conn, values, '')
        return _ui(request, session, ident, revision, key, values, choices)

    default_markup = _ui(request, session, ident, 0, key, defaults)
    return web._stream_page('Tambah biaya multibaris', session, request, load, default_markup)


async def _body(request):
    if request.headers.get('content-type','').partition(';')[0].lower().strip()!='application/x-www-form-urlencoded':
        raise HTTPException(415, 'Format formulir tidak didukung.')
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY:
            raise HTTPException(413, 'Formulir biaya terlalu besar.')
        body.extend(chunk)
    try:
        return baca_form(bytes(body))
    except DokumenTidakValid as exc:
        raise HTTPException(422, str(exc)) from None


@router.post(URL + '/{ident}')
async def ubah(request: Request, ident: UUID):
    values, context = await _body(request)
    # Synchronous DB I/O runs off the event loop.
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_ubah, request, ident, values, context)


def _ubah(request, ident, values, context):
    session = _ref(request)
    try:
        revision = context['revisi']
        if not revision.isascii() or not revision.isdecimal() or len(revision)>10 or int(revision)>2147483646:
            raise ValueError
        revision = int(revision)
        key, company = UUID(context['request_key']), UUID(context['company'])
    except ValueError:
        raise HTTPException(422, 'Identitas draf tidak valid.') from None
    csrf = context['csrf']
    if not csrf.isascii():
        raise HTTPException(403, 'Permintaan tidak sah.')
    web._csrf(request, session, csrf)
    web._check_company(session, company)
    q = context.get('q','').strip()
    if len(q)>100 or any(ord(char)<32 or 127<=ord(char)<=159 for char in q):
        raise HTTPException(422,'Pencarian penerima tidak valid.')
    action = context.get('aksi','')
    focus, note, status = None, '', 200
    if action=='simpan':
        try:
            # Explicit save only; the DB routine validates shape, scope and replay. No posting method exists here.
            day = date.fromisoformat(values['tanggal'])
            with web._principal(session) as conn:
                conn.execute("""SELECT lajur.simpan_draf_dokumen_biaya(%s,%s,%s,%s,%s,%s,%s)""",
                             (ident,revision,key,values['nomor'],day,values['referensi'],Jsonb(values['items']))).fetchone()
            return RedirectResponse(f'{URL}/{ident}',status_code=303)
        except (ValueError, psycopg.errors.InvalidTextRepresentation, psycopg.errors.InvalidParameterValue):
            note,status = 'Periksa tanggal, nomor, dan isi draf. Isian tetap tersedia.',422
        except (psycopg.errors.UniqueViolation, psycopg.errors.TooManyRows):
            note,status = 'Nomor sudah dipakai atau draf sudah berubah. Tidak ada data yang ditimpa.',409
    elif action=='tambah' or ROW_ACTION.fullmatch(action):
        try:
            values, focus = susun_item(values, action)
        except DokumenTidakValid as exc:
            note, status = str(exc),422
    elif action in ('', 'periksa'):
        note = 'Periksa semua item sebelum menyimpan. Belum ada perubahan pada pembukuan.'
    with web._principal(session,read_snapshot=True) as conn:
        choices = _choices(conn,values,q)
    response = web._page('Tambah biaya multibaris',_ui(request,session,ident,revision,key,values,choices,
                                                     focus=focus,error=note,q=q),session)
    response.status_code = status
    return response

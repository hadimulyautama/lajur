"""Editor draf untuk pengujian. Router ini belum dipasang di aplikasi Beta."""
from datetime import date
from html import escape
from uuid import UUID, uuid4
from urllib.parse import parse_qsl

import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from . import biaya_terutang, dokumen_biaya_laporan, kas_bank, koreksi_item_gate, web
from .dokumen_biaya import DokumenTidakValid
from .dokumen_biaya_form import MAX_BODY, ROW_ACTION, baca_form, form_workspace, susun_item
from .jurnal import JurnalTidakValid, nilai_minor

router = APIRouter()
URL = '/biaya/dokumen'


def _ref(request):
    session = web._session(request)
    if session[1] is None:
        raise HTTPException(403, 'Pilih perusahaan terlebih dahulu.')
    return session



def daftar_dokumen(request, session, q='', page=1):
    if not 1<=page<=100000 or len(q)>100 or '\x00' in q:
        raise HTTPException(422,'Pencarian atau halaman biaya tidak valid.')
    columns = ('Nomor','Tanggal','Referensi','Item','Total diposting','Status')
    headers = ''.join(f'<th scope="col">{v}</th>' for v in columns)
    fixed = (f'<p class="subtitle">Biaya langsung dan terutang dalam satu dokumen.</p>'
             f'<p><a class="action" href="{URL}/baru">Tambah biaya</a> · '
             f'<a href="{URL}/laporan">Saldo utang per item</a> · '
             '<a href="/biaya-terutang">Biaya terutang lama</a></p>'
             '<form method="get" action="/biaya"><label>Cari nomor atau referensi'
             f'<input type="search" name="q" maxlength="100" value="{escape(q,quote=True)}"></label>'
             '<button>Cari</button></form>')
    def table(rows=None):
        body = ''
        for ident,number,day,ref,count,total,is_posted in (rows or [])[:100]:
            values = (day.isoformat(),ref,count,kas_bank.rupiah(total) if is_posted else '—',
                      'Diposting' if is_posted else 'Draf')
            body += (f'<tr><td><a href="{URL}/{ident}">{escape(number)}</a></td>'
                     + ''.join(f'<td>{escape(str(v))}</td>' for v in values) + '</tr>')
        if rows==[]:
            note = 'Tidak ada hasil yang cocok.' if q or page>1 else 'Belum ada dokumen biaya.'
            body = f'<tr><td colspan="6">{note}</td></tr>'
        return (f'<section class="panel"><div class="table-wrap" tabindex="0" aria-label="Dokumen biaya">'
                f'<table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div></section>')
    def load():
        from .produk_web import navigate
        with web._principal(session,read_snapshot=True) as conn:
            rows = conn.execute("""WITH daftar AS (
                SELECT d.perusahaan_id,d.id,d.nomor,d.tanggal,d.referensi,jsonb_array_length(d.item) AS n
                FROM lajur.draf_dokumen_biaya d WHERE strpos(lower(d.nomor),lower(%s))>0
                     OR strpos(lower(d.referensi),lower(%s))>0
                ORDER BY d.tanggal DESC,d.id LIMIT 101 OFFSET %s
            )
            SELECT d.id,d.nomor,d.tanggal,d.referensi,d.n,
                coalesce((SELECT sum(i.jumlah) FROM lajur.item_dokumen_biaya i
                    WHERE (i.perusahaan_id,i.dokumen_id)=(d.perusahaan_id,d.id)),0),
                p.jurnal_id IS NOT NULL FROM daftar d LEFT JOIN lajur.posting_dokumen_biaya p
                    ON (p.perusahaan_id,p.id)=(d.perusahaan_id,d.id)
                ORDER BY d.tanggal DESC,d.id""",(q,q,(page-1)*100)).fetchall()
        return table(rows)+navigate('/biaya',page,len(rows)>100,{'q':q})
    return web._stream_page('Biaya',session,request,load,table(),fixed=fixed)


def _draft(conn, ident):
    return conn.execute('''SELECT d.nomor,d.tanggal,d.referensi,d.item,d.revisi,p.jurnal_id
                           FROM lajur.draf_dokumen_biaya d LEFT JOIN lajur.posting_dokumen_biaya p
                           ON (p.perusahaan_id,p.id)=(d.perusahaan_id,d.id)
                           WHERE d.id=%s''', (ident,)).fetchone()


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
              AND v.metode='umum'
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
             + '<button type="submit" name="aksi" value="simpan" formnovalidate>Simpan draf</button></fieldset></form>'
            + (f'<p><a href="{URL}/{ident}/posting">Periksa dan posting draf tersimpan</a></p>' if enabled and revision else ''))


@router.get(URL + '/baru')
def baru(request: Request):
    _ref(request)
    return RedirectResponse(f'{URL}/{uuid4()}?baru=1', status_code=303)


@router.get(URL + '/laporan')
def laporan(request: Request, sampai: str = '', page: int = 1):
    session = _ref(request)
    try:
        day = date.fromisoformat(sampai) if sampai else biaya_terutang.hari_ini()
    except ValueError:
        raise HTTPException(422,'Tanggal laporan tidak valid.') from None
    if not 1<=page<=100000:
        raise HTTPException(422,'Halaman laporan tidak valid.')
    columns = ('Penerima','Nomor','Item','Jatuh tempo','Akun utang','Nilai awal','Dibayar','Sisa')
    headers = ''.join(f'<th scope="col">{label}</th>' for label in columns)
    fixed = ('<p><a href="/biaya">Kembali ke Biaya</a></p>'
             '<p>Saldo utang dokumen multibaris pada tanggal yang dipilih. Belum mencakup dokumen biaya lama.</p>'
             f'<form method="get" action="{URL}/laporan"><label>Sampai tanggal'
             f'<input type="date" name="sampai" value="{day.isoformat()}"></label><button>Tampilkan</button></form>')
    def section(rows=None):
        body = ''
        if rows == []:
            body = '<tr><td colspan="8">Tidak ada utang sampai tanggal ini.</td></tr>'
        for row in rows or ():
            cells = (row[1],row[3],row[4],row[5],row[6],kas_bank.rupiah(row[7]),kas_bank.rupiah(row[9]),kas_bank.rupiah(row[10]))
            body += '<tr>' + ''.join(f'<td>{escape(str(x))}</td>' for x in cells) + '</tr>'
        return (f'<section class="panel"><div class="table-wrap" tabindex="0" aria-label="Rincian pengakuan utang">'
                f'<table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div></section>')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            rows, control = dokumen_biaya_laporan.pengakuan(conn,day,page)
        compare = ''.join(f'<li>Akun {escape(kode)}: rincian {kas_bank.rupiah(rincian)}, '
                           f'jurnal {kas_bank.rupiah(buku)}, selisih {kas_bank.rupiah(selisih)}</li>'
                           for kode,rincian,buku,selisih in control)
        navigation = (f'<a href="{URL}/laporan?sampai={day.isoformat()}&amp;page={page-1}">Sebelumnya</a>' if page>1 else '')
        if len(rows)>100 and page<100000:
            navigation += f' <a href="{URL}/laporan?sampai={day.isoformat()}&amp;page={page+1}">Berikutnya</a>'
        return section(rows[:100]) + navigation + ('<section class="panel"><h2>Cocokkan dengan jurnal dokumen</h2>'
                                f'<ul>{compare}</ul></section>' if compare else '')
    return web._stream_page('Saldo utang Biaya',session,request,load,section(),fixed=fixed)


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
            elif row[5] is not None:
                return _posted(row, ident, _detail_items(conn,ident), _riwayat_bayar(conn,ident))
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



def _detail_items(conn, ident):
    no_reversal = ''
    if koreksi_item_gate.installed(conn):
        no_reversal = ''' AND NOT EXISTS (SELECT FROM lajur.koreksi_pembayaran_item k
                            WHERE (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id))'''
    return conn.execute('''SELECT i.urutan,i.nama_penerima,i.uraian,i.akun_lawan,
        i.dasar,i.ppn,i.jumlah,i.mode_bayar,
        i.jumlah-coalesce((SELECT sum(p.jumlah) FROM lajur.pembayaran_item_biaya p
            WHERE (p.perusahaan_id,p.dokumen_id,p.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)'''
            +no_reversal+'''),0)
        FROM lajur.item_dokumen_biaya i WHERE i.dokumen_id=%s ORDER BY i.urutan''',(ident,)).fetchall()


def _riwayat_bayar(conn, ident):
    if koreksi_item_gate.installed(conn):
        sql = '''SELECT p.jurnal_id,p.urutan,p.tanggal,p.akun_kas,p.jumlah,
                        k.jurnal_id,k.tanggal,k.alasan
                 FROM lajur.pembayaran_item_biaya p LEFT JOIN lajur.koreksi_pembayaran_item k
                   ON (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)
                 WHERE p.dokumen_id=%s ORDER BY p.tanggal DESC,p.jurnal_id LIMIT 101'''
    else:
        sql = '''SELECT p.jurnal_id,p.urutan,p.tanggal,p.akun_kas,p.jumlah,NULL,NULL,NULL
                 FROM lajur.pembayaran_item_biaya p WHERE p.dokumen_id=%s
                 ORDER BY p.tanggal DESC,p.jurnal_id LIMIT 101'''
    return conn.execute(sql,(ident,)).fetchall()


def _posted(row, ident, items, history):
    entries = []
    for no,nama,uraian,akun,dasar,ppn,jumlah,mode,sisa in items:
        nilai = f'{kas_bank.rupiah(jumlah)} (PPN {kas_bank.rupiah(ppn)})'
        status = 'Dibayar langsung' if mode=='langsung' else f'Sisa {kas_bank.rupiah(sisa)}'
        action = (f' · <a href="{URL}/{ident}/item/{no}/bayar">Catat pembayaran item {no}</a>'
                  if mode=='terutang' and sisa>0 else '')
        entries.append(f'<li><strong>Item {no} · {escape(nama)}</strong><br>'
                       f'{escape(uraian)} · {escape(akun)} · {nilai}<br>{status}{action}</li>')
    payments = []
    for payment,no,day,account,amount,reverse,rev_day,reason in history[:100]:
        operation = ''
        if reverse:
            operation = f' · <a href="/jurnal/{reverse}">Dibalik {rev_day.isoformat()}</a>: {escape(reason)}'
        elif koreksi_item_gate.enabled():
            operation = f' · <a href="{URL}/{ident}/pembayaran/{payment}/koreksi">Koreksi pembayaran item {no}</a>'
        payments.append(f'<li>Item {no} · {day.isoformat()} · {escape(account)} · {kas_bank.rupiah(amount)} · '
                        f'<a href="/jurnal/{payment}">Jurnal pembayaran</a>{operation}</li>')
    timeline = ('<section class="panel"><h2>Riwayat pembayaran</h2><ul>'+''.join(payments)+'</ul>'
                + ('<p>Menampilkan 100 pembayaran terakhir. Ringkasan saldo mencakup seluruh riwayat.</p>'
                   if len(history)>100 else '') + '</section>') if payments else ''
    return (f'<section class="panel"><h2>{escape(row[0])}</h2><p>Sudah diposting untuk {row[1].isoformat()}.</p>'
            f'<p><a href="/jurnal/{row[5]}">Lihat jurnal</a> · '
            f'<a href="{URL}/laporan">Saldo utang per penerima</a></p>'
            '<ol class="biaya-posted-items">'+''.join(entries)+'</ol></section>'+timeline)


@router.get(URL + '/{ident}/posting')
def posting_confirm(request: Request, ident: UUID):
    session = _ref(request)
    with web._principal(session,read_snapshot=True) as conn:
        row = _draft(conn,ident)
        if not row:
            raise HTTPException(404,'Draf tidak tersedia.')
        if row[5] is not None:
            return web._page('Biaya sudah diposting',_posted(row,ident,_detail_items(conn,ident),_riwayat_bayar(conn,ident)),session)
        values = dict(nomor=row[0],tanggal=row[1].isoformat(),referensi=row[2],items=row[3])
        choices = _choices(conn,values,'')
    body = (f'<p>Dokumen {escape(row[0])} · {row[1].isoformat()}. Hanya versi tersimpan yang diposting.</p>'
            f'<p><a href="{URL}/{ident}">Kembali untuk mengubah draf</a></p>'
            + '<p>Untuk item berpajak, cocokkan referensi dan perlakuan PPN dengan dokumen pendukung. '
            'Lajur tidak menetapkan hak pengkreditan.</p>'
            + '<fieldset disabled>' + form_workspace(values,choices) + '</fieldset>'
            + f'<form method="post" action="{URL}/{ident}/posting">'
            + web._hidden(request.cookies.get('lajur_csrf','')) + web._company_hidden(session)
            + _hidden('request_key',uuid4()) + _hidden('revisi',row[4])
            + '<button type="submit">Posting draf Biaya</button></form>')
    return web._page('Periksa draf tersimpan',body,session)


@router.post(URL + '/{ident}/posting')
async def posting_submit(request: Request, ident: UUID):
    if request.headers.get('content-type','').partition(';')[0].lower().strip()!='application/x-www-form-urlencoded':
        raise HTTPException(415,'Format formulir tidak didukung.')
    body = bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>4096:
            raise HTTPException(413,'Permintaan terlalu besar.')
        body.extend(chunk)
    try:
        pairs = parse_qsl(body.decode('ascii'),strict_parsing=True,max_num_fields=4,errors='strict')
        data = dict(pairs)
        if len(pairs)!=4 or set(data)!={'csrf','company','request_key','revisi'}:
            raise ValueError
        if not data['revisi'].isascii() or not data['revisi'].isdecimal() or len(data['revisi'])>10:
            raise ValueError
        revision, key, company = int(data['revisi']), UUID(data['request_key']), UUID(data['company'])
        if not 1<=revision<=2147483647:
            raise ValueError
    except (ValueError,UnicodeError):
        raise HTTPException(422,'Identitas posting tidak valid.') from None
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_posting, request, ident, data['csrf'], company, revision, key)


def _posting(request, ident, csrf, company, revision, key):
    session = _ref(request)
    if not csrf.isascii():
        raise HTTPException(403, 'Permintaan tidak sah.')
    web._csrf(request,session,csrf)
    web._check_company(session,company)
    try:
        with web._principal(session) as conn:
            conn.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(ident,revision,key)).fetchone()
    except (psycopg.errors.InvalidParameterValue,psycopg.errors.InvalidDatetimeFormat,
            psycopg.errors.DatetimeFieldOverflow,psycopg.errors.RaiseException,psycopg.errors.TooManyRows):
        page = web._page('Posting belum dilakukan',
            f'<p role="alert">Periksa revisi, kelengkapan item, akun, pajak dan periode jurnal.</p>'
            f'<p><a href="{URL}/{ident}">Buka draf tersimpan</a></p>',session)
        page.status_code = 409
        return page
    return RedirectResponse(f'{URL}/{ident}',status_code=303)



def _pay_form(request,session,ident,ordinal,key,values=None,error=''):
    values = values or {}
    with web._principal(session,read_snapshot=True) as conn:
        item = next((x for x in _detail_items(conn,ident) if x[0]==ordinal and x[7]=='terutang'),None)
        if item is None:
            raise HTTPException(404,'Item terutang tidak tersedia.')
        accounts = [(code,name) for code,name,kind in conn.execute(kas_bank.PILIHAN).fetchall() if kind=='aset']
    history = f'<a href="{URL}/{ident}">Kembali ke dokumen</a>'
    if item[8]<=0:
        return web._page('Item sudah lunas',history,session)
    def txt(value):
        return escape(str(value), quote=True)
    options = ''.join(f'<option value="{txt(code)}"'+(' selected' if values.get('rekening')==code else '')
                      +f'>{txt(code)} · {txt(name)}</option>' for code,name in accounts)
    current_day = values.get('tanggal',biaya_terutang.hari_ini().isoformat())
    error_html = f'<p role="alert" autofocus tabindex="-1">{txt(error)}</p>' if error else ''
    body = (f'<p>{history}</p><p>{txt(item[1])} · {txt(item[2])} · Sisa tercatat {kas_bank.rupiah(item[8])}</p>'
            '<p>Hanya mencatat pembayaran yang sudah dilakukan. Tidak memindahkan uang.</p>'
            + error_html + f'<form method="post" action="{URL}/{ident}/item/{ordinal}/bayar">'
            + web._hidden(request.cookies.get('lajur_csrf','')) + web._company_hidden(session) + _hidden('request_key',key)
            + f'<label>Tanggal pembayaran<input name="tanggal" type="date" required value="{txt(current_day)}"></label>'
            + '<label>Dibayar dari<select name="rekening" required><option value="">Pilih rekening</option>'
            + options + '</select></label><label>Jumlah pembayaran (Rp)'
            + f'<input name="jumlah" inputmode="decimal" maxlength="16" value="{txt(values.get("jumlah",""))}" required></label>'
            + '<button type="submit">Catat pembayaran</button></form>')
    return web._page('Catat pembayaran item',body,session)


@router.get(URL+'/{ident}/item/{ordinal}/bayar')
def bayar_form(request: Request, ident: UUID, ordinal: int):
    session = _ref(request)
    if not 1<=ordinal<=40:
        raise HTTPException(404,'Item terutang tidak tersedia.')
    return _pay_form(request,session,ident,ordinal,uuid4())


@router.post(URL+'/{ident}/item/{ordinal}/bayar')
async def bayar_submit(request: Request, ident: UUID, ordinal: int):
    if not 1<=ordinal<=40:
        raise HTTPException(404,'Item terutang tidak tersedia.')
    if request.headers.get('content-type','').partition(';')[0].lower().strip()!='application/x-www-form-urlencoded':
        raise HTTPException(415,'Format formulir tidak didukung.')
    body = bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>4096:
            raise HTTPException(413,'Permintaan terlalu besar.')
        body.extend(chunk)
    try:
        pairs = parse_qsl(body.decode('ascii'),strict_parsing=True,keep_blank_values=True,max_num_fields=6,errors='strict')
        data = dict(pairs)
        if len(pairs)!=6 or set(data)!={'csrf','company','request_key','tanggal','rekening','jumlah'}:
            raise ValueError
        key, company = UUID(data['request_key']), UUID(data['company'])
    except (ValueError,UnicodeError):
        raise HTTPException(422,'Identitas pembayaran tidak valid.') from None
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_pay,request,ident,ordinal,key,company,data)


def _pay(request,ident,ordinal,key,company,data):
    session = _ref(request)
    if not data['csrf'].isascii():
        raise HTTPException(403,'Permintaan tidak sah.')
    web._csrf(request,session,data['csrf'])
    web._check_company(session,company)
    try:
        day = date.fromisoformat(data['tanggal'])
        value = nilai_minor(data['jumlah'])
        with web._principal(session) as conn:
            conn.execute('SELECT lajur.bayar_item_biaya(%s,%s::smallint,%s,%s,%s,%s)',
                         (ident,ordinal,key,day,data['rekening'],value)).fetchone()
    except (ValueError,JurnalTidakValid,psycopg.errors.InvalidParameterValue,psycopg.errors.InvalidTextRepresentation,
            psycopg.errors.RaiseException,psycopg.errors.TooManyRows):
        response = _pay_form(request,session,ident,ordinal,key,data,
                             'Pembayaran tidak dicatat. Periksa rekening, jumlah, periode, dan sisa item.')
        response.status_code = 422
        return response
    return RedirectResponse(f'{URL}/{ident}',status_code=303)



def _koreksi_screen(request,session,ident,payment,key,values=None,error=''):
    values=values or {}
    with web._principal(session,read_snapshot=True) as conn:
        row=conn.execute('''SELECT p.urutan,p.tanggal,p.akun_kas,p.jumlah,i.nama_penerima,k.jurnal_id
           FROM lajur.pembayaran_item_biaya p JOIN lajur.item_dokumen_biaya i
             ON (i.perusahaan_id,i.dokumen_id,i.urutan)=(p.perusahaan_id,p.dokumen_id,p.urutan)
           LEFT JOIN lajur.koreksi_pembayaran_item k
             ON (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)
           WHERE (p.dokumen_id,p.jurnal_id)=(%s,%s)''',(ident,payment)).fetchone()
    if not row:
        raise HTTPException(404,'Pembayaran tidak tersedia.')
    no,day,bank,amount,payee,reversal=row
    back=f'<p><a href="{URL}/{ident}">Kembali ke dokumen</a></p>'
    if reversal:
        return web._page('Pembayaran sudah dibalik',
                         back+f'<p><a href="/jurnal/{reversal}">Lihat jurnal balik</a></p>',session)
    def txt(x):
        return escape(str(x),quote=True)
    notice=f'<p role="alert" tabindex="-1" autofocus>{txt(error)}</p>' if error else ''
    chosen=values.get('tanggal',max(day,biaya_terutang.hari_ini()).isoformat())
    body=(back+f'<p>Item {no} · {txt(payee)} · {kas_bank.rupiah(amount)} dari {txt(bank)} pada {day.isoformat()}.</p>'
         f'<p><a href="/jurnal/{payment}">Lihat jurnal pembayaran asli</a></p>'
         '<p>Koreksi membuat jurnal balik dan membuka kembali utang item ini pada tanggal yang dipilih. '
         'Catatan awal tetap ada. Ini tidak mengembalikan dana di bank.</p>'
         +notice+f'<form method="post" action="{URL}/{ident}/pembayaran/{payment}/koreksi">'
         +web._hidden(request.cookies.get('lajur_csrf',''))+web._company_hidden(session)+_hidden('request_key',key)
         +f'<label>Tanggal koreksi<input type="date" name="tanggal" required min="{day.isoformat()}" value="{txt(chosen)}"></label>'
         +f'<label>Alasan koreksi<input name="alasan" maxlength="420" required value="{txt(values.get("alasan",""))}"></label>'
         +'<button type="submit">Posting jurnal balik</button></form>')
    return web._page('Koreksi pembayaran item',body,session)


def _koreksi_session(request):
    if not koreksi_item_gate.enabled():
        raise HTTPException(404,'Tidak tersedia.')
    return _ref(request)


@router.get(URL+'/{ident}/pembayaran/{payment}/koreksi')
def koreksi_form(request: Request, ident: UUID, payment: UUID):
    return _koreksi_screen(request,_koreksi_session(request),ident,payment,uuid4())


@router.post(URL+'/{ident}/pembayaran/{payment}/koreksi')
async def koreksi_submit(request: Request, ident: UUID, payment: UUID):
    if not koreksi_item_gate.enabled():
        raise HTTPException(404,'Tidak tersedia.')
    if request.headers.get('content-type','').partition(';')[0].lower().strip()!='application/x-www-form-urlencoded':
        raise HTTPException(415,'Format formulir tidak didukung.')
    body=bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>4096:
            raise HTTPException(413,'Permintaan terlalu besar.')
        body.extend(chunk)
    try:
        pairs=parse_qsl(body.decode('ascii'),strict_parsing=True,keep_blank_values=True,max_num_fields=5,errors='strict')
        data=dict(pairs)
        if len(pairs)!=5 or set(data)!={'csrf','company','request_key','tanggal','alasan'}:
            raise ValueError
        key,company=UUID(data['request_key']),UUID(data['company'])
    except (ValueError,UnicodeError):
        raise HTTPException(422,'Formulir koreksi tidak valid.') from None
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_save_koreksi,request,ident,payment,key,company,data)


def _save_koreksi(request,ident,payment,key,company,data):
    session=_koreksi_session(request)
    if not data['csrf'].isascii():
        raise HTTPException(403,'Permintaan tidak sah.')
    web._csrf(request,session,data['csrf'])
    web._check_company(session,company)
    try:
        day=date.fromisoformat(data['tanggal'])
        if '\x00' in data['alasan'] or len(data['alasan'])>420:
            raise ValueError
        with web._principal(session) as conn:
            conn.execute('SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)',
                         (ident,payment,key,day,data['alasan'])).fetchone()
    except (ValueError,psycopg.errors.InvalidParameterValue,psycopg.errors.RaiseException,psycopg.errors.TooManyRows):
        response=_koreksi_screen(request,session,ident,payment,key,data,
           'Koreksi tidak dicatat. Periksa tanggal, periode, status pembayaran dan akun asal.')
        response.status_code=409
        return response
    return RedirectResponse(f'{URL}/{ident}',status_code=303)

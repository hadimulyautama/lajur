"""Alur Biaya multibaris: draf, peninjauan, posting dan pembayaran eksplisit."""
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from .list_paging import sql as list_sql,controls as list_controls
from .tampilan_tanggal import tanggal_tampil
import json
from datetime import date
from zoneinfo import ZoneInfo
from . import dokumen_biaya_parsial_gate as partial
from html import escape
from uuid import UUID, uuid4
from urllib.parse import parse_qsl

import psycopg
from psycopg.types.json import Jsonb
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse, JSONResponse

from . import biaya_terutang, dokumen_biaya_laporan, dokumen_biaya_preview, kas_bank, koreksi_item_gate, web
from .dokumen_biaya import DokumenTidakValid
from .dokumen_biaya_form import FORM_BEHAVIOR, MAX_BODY, ROW_ACTION, baca_form, form_workspace, susun_item, pembayaran_ui, susun_pembayaran
from . import dokumen_biaya_duplikat as duplikat
from . import dokumen_biaya_hapus_gate as removal
from . import dokumen_biaya_koreksi as koreksi_dokumen, dokumen_biaya_koreksi_gate as koreksi_dokumen_gate
from .dokumen_biaya_langsung import simpan_dan_posting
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
             '<a href="/biaya-terutang">Biaya format sebelumnya</a> · <a href="/biaya/riwayat-dihapus">Riwayat dihapus</a></p>'
             '<form method="get" action="/biaya"><label>Cari nomor atau referensi'
             f'<input type="search" name="q" maxlength="100" value="{escape(q,quote=True)}"></label>'
             '<button>Cari</button></form>')
    def table(rows=None):
        body = ''
        for ident,number,day,ref,count,total,is_posted in (rows or [])[:list_size()]:
            values = (tanggal_tampil(day),ref,count,kas_bank.rupiah(total) if is_posted else '—',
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
            notice=''
            try:deleted_id=UUID(request.query_params.get('dihapus',''))
            except (ValueError,AttributeError):deleted_id=None
            if deleted_id and removal.installed(conn):
                if not removal.ready(conn):raise RuntimeError('Metadata Hapus biaya tidak lengkap.')
                if conn.execute('SELECT 1 FROM lajur.penghapusan_biaya WHERE id=%s AND pengguna_id=%s',(deleted_id,session[0])).fetchone():
                    notice='<p role="status">Biaya berhasil dihapus.</p>'
            if koreksi_dokumen_gate.installed(conn):
                query=koreksi_dokumen.LIST_CURRENT.replace('WHERE NOT EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya nxt',
                    'WHERE true '+removal.active_filter(conn)+' AND NOT EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya nxt')
                rows=partial.execute(conn,list_sql(query),(q,q,q,list_offset(page))).fetchall()
            else:
                rows = partial.execute(conn,list_sql("""WITH daftar AS (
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
                ORDER BY d.tanggal DESC,d.id"""),(q,q,list_offset(page))).fetchall()
        return notice+table(rows)+navigate('/biaya',page,len(rows)>list_size(),{'q':q})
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
    selected_taxes = []
    for item in values.get('items') or ():
        try:
            selected_taxes.append(UUID(item.get('versi_pajak', '')))
        except (ValueError, AttributeError, TypeError):
            pass
    tax = conn.execute("""
        SELECT v.id::text,p.kode||' · '||p.nama||' · '||to_char(v.mulai,'DD-MM-YYYY')
        FROM lajur.pajak p JOIN lajur.versi_pajak v
          ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
        WHERE p.arah='beli' AND p.aktif AND v.perlakuan IN ('terutang','nol')
              AND v.metode='umum'
        ORDER BY (v.id=ANY(%s::uuid[])) DESC,p.kode,v.mulai DESC,v.id LIMIT 80
    """, (selected_taxes,)).fetchall()
    return {'penerima': contacts, 'akun_beban': [(code,name) for code,name,kind in accounts if kind=='beban'],
            'akun_kas': [(code,name) for code,name,kind in accounts if kind=='aset'], 'pajak': tax}


def _hidden(key, value):
    return f'<input type="hidden" name="{key}" value="{escape(str(value), quote=True)}">'


def _ui(request, session, ident, revision, key, values, choices=None, *, focus=None, error='', q='', preview='', payment_ui=None, source=None, source_notice=''):
    enabled = choices is not None
    preview, detail_marker, detail_content = preview.partition('<details>')
    preview_details = detail_marker + detail_content
    payment_ui = payment_ui or pembayaran_ui(None, values.get('items') or [{}])
    alert = f'<p role="alert" tabindex="-1" autofocus>{escape(error)}</p>' if error else ''
    return ('<div class="biaya-editor-region"><style>.biaya-editor fieldset{min-width:0}.biaya-editor .biaya-form-fields{border:0;padding:0;margin:0}'
            '.biaya-editor .biaya-item{border:1px solid #ccdcd3;border-radius:12px;margin:10px 0;padding:10px 14px 14px}'
            '.biaya-item-actions{display:flex;gap:8px;flex-wrap:wrap}.biaya-item-actions button{background:#eef5ef;color:#22513e}'
            '.biaya-editor legend{font-weight:700}</style>'
            + duplikat.actions(ident if enabled and revision else None,draft=True)
            + source_notice
            + '<p data-form-action-status role="status" aria-live="polite" hidden></p>'
            + '<p class="subtitle">Isi biaya, periksa ringkasannya, lalu simpan sekali untuk mencatat pembukuan.</p>' + alert
            + f'<form class="biaya-editor"'+(' data-inline-actions="1"' if source else '')+f' method="post" action="{URL}/{ident}">'
            + web._hidden(request.cookies.get('lajur_csrf','')) + web._company_hidden(session)
            + _hidden('request_key',key) + _hidden('revisi',revision)
            + (_hidden('salinan_dari',source) if source else '')
            + _hidden('ui_pembayaran',json.dumps(payment_ui,ensure_ascii=True,separators=(',',':')))
            + ('<fieldset class="biaya-form-fields">' if enabled else '<fieldset class="biaya-form-fields" disabled>')
            + '<button type="submit" name="aksi" value="periksa" hidden formnovalidate tabindex="-1">Periksa isian</button>'
            + '<div class="biaya-layout"><div><div class="biaya-default biaya-js-only" hidden>'
              '<label><input type="checkbox" role="switch" data-bayar-nanti>Bayar Nanti</label>'
              '<p>Berlaku untuk item yang mengikuti dokumen. Atur pengecualian pada item bila pembayarannya berbeda.</p></div>'
            + form_workspace(values, choices or {}, focus=focus, scope='loaded' if enabled else 'shell')
            + '<details class="panel biaya-contact-search"><summary>Cari penerima lain</summary>'
              '<label>Cari penerima<input name="q" type="search" maxlength="100" value="' + escape(q,quote=True)
            + '"></label><button type="submit" name="aksi" value="cari" formnovalidate>Cari penerima</button></details></div>'
            + '<aside class="panel biaya-summary" aria-label="Ringkasan sebelum simpan"><h2>Ringkasan biaya</h2>'
              '<p data-preview-status role="status" aria-live="polite">Lengkapi item untuk melihat dampaknya.</p>'
              '<template data-preview-placeholder>' + dokumen_biaya_preview.inline_scaffold() + '</template>'
              '<div data-inline-preview>' + (preview or dokumen_biaya_preview.inline_scaffold()) + '</div>'
              '<button type="button" class="secondary biaya-js-only" data-preview-retry hidden>Hitung lagi</button>'
              '<noscript><p>Pilih Periksa isian untuk menghitung ringkasan sebelum simpan.</p>'
              '<button type="submit" name="aksi" value="periksa" formnovalidate>Periksa isian</button></noscript>'
              '<button type="submit" name="aksi" value="simpan_langsung" data-save-direct>Simpan Biaya</button>'
              '<button type="submit" class="secondary" name="aksi" value="simpan" formnovalidate>Simpan draf</button>'
              '<a class="cancel" href="/biaya">Batal</a>'
              '<div data-inline-details>' + preview_details + '</div>'
              '<p class="muted">Simpan Biaya mencatat beban, rekening dan utang. Tidak memindahkan uang di bank.</p>'
              '</aside></div></fieldset></form>'
            + (f'<p><a href="{URL}/{ident}/posting">Periksa dan posting draf tersimpan</a></p>' if enabled and revision else '') + FORM_BEHAVIOR+'</div>')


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
            cells = (row[1],row[3],row[4],tanggal_tampil(row[5]),row[6],kas_bank.rupiah(row[7]),kas_bank.rupiah(row[9]),kas_bank.rupiah(row[10]))
            body += '<tr>' + ''.join(f'<td>{escape(str(x))}</td>' for x in cells) + '</tr>'
        return (f'<section class="panel"><div class="table-wrap" tabindex="0" aria-label="Rincian pengakuan utang">'
                f'<table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div></section>')
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            rows, control = dokumen_biaya_laporan.pengakuan(conn,day,page)
        compare = ''.join(f'<li>Akun {escape(kode)}: rincian {kas_bank.rupiah(rincian)}, '
                           f'jurnal {kas_bank.rupiah(buku)}, selisih {kas_bank.rupiah(selisih)}</li>'
                           for kode,rincian,buku,selisih in control)
        navigation=list_controls(URL+'/laporan',page,len(rows)>list_size(),dict(sampai=day.isoformat()),count=len(rows))
        return section(rows[:list_size()]) + navigation + ('<section class="panel"><h2>Cocokkan dengan jurnal dokumen</h2>'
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
                return _posted_detail(conn,row,ident)
            else:
                receipt=removal.receipt(conn,ident)
                if receipt:return '<section class="panel">'+_removed_markup(ident,receipt)+'<a href="/biaya">Kembali ke Biaya</a></section>'
                values, revision = dict(nomor=row[0], tanggal=row[1].isoformat(), referensi=row[2], items=row[3]), row[4]
            choices = _choices(conn, values, '')
            delete_link=('<p><a href="'+URL+'/'+str(ident)+'/hapus">Hapus</a></p>' if row and removal.enabled() and removal.ready(conn) else '')
        return _ui(request, session, ident, revision, key, values, choices)+delete_link

    default_markup = _ui(request, session, ident, 0, key, defaults)
    return web._stream_page('Biaya multibaris', session, request, load, default_markup)


def _copy_notice(conn,ident,row):
    return duplikat.notice(row,ident,meta=koreksi_dokumen.info(conn,ident) if row and row[5] is not None else None)


@router.get(URL + '/{ident}/duplikat')
def duplikat_form(request: Request, ident: UUID):
    session = _ref(request)
    target, key = uuid4(), uuid4()
    defaults = dict(nomor='',tanggal=biaya_terutang.hari_ini().isoformat(),referensi='',items=[{}])
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            row = _draft(conn,ident)
            if row is None:
                return '<section class="panel" role="alert"><p>Dokumen sumber tidak tersedia di perusahaan aktif.</p><a href="/biaya">Kembali ke Biaya</a></section>'
            values = duplikat.salin_isian(row,biaya_terutang.hari_ini())
            choices = _choices(conn,values,'')
            source_notice=_copy_notice(conn,ident,row)
        return _ui(request,session,target,0,key,values,choices,source=ident,source_notice=source_notice)
    return web._stream_page('Duplikat Biaya',session,request,load,
        _ui(request,session,target,0,key,defaults))


async def _body(request, *, koreksi=False):
    if request.headers.get('content-type','').partition(';')[0].lower().strip()!='application/x-www-form-urlencoded':
        raise HTTPException(415, 'Format formulir tidak didukung.')
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY:
            raise HTTPException(413, 'Formulir biaya terlalu besar.')
        body.extend(chunk)
    try:
        return baca_form(bytes(body),koreksi=koreksi)
    except DokumenTidakValid as exc:
        raise HTTPException(422, str(exc)) from None


@router.post(URL + '/{ident}')
async def ubah(request: Request, ident: UUID):
    values, context = await _body(request)
    # Synchronous DB I/O runs off the event loop.
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_ubah, request, ident, values, context)


def _identity(request, context, *, max_revision=2147483646):
    session = _ref(request)
    try:
        revision = context['revisi']
        if not revision.isascii() or not revision.isdecimal() or len(revision)>10 or int(revision)>max_revision:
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
    return session, revision, key, company


def _ubah(request, ident, values, context):
    session, revision, key, company = _identity(request, context)
    q = context.get('q','').strip()
    if len(q)>100 or any(ord(char)<32 or 127<=ord(char)<=159 for char in q):
        raise HTTPException(422,'Pencarian penerima tidak valid.')
    action = context.get('aksi','')
    focus, note, status = None, '', 200
    payment_ui = pembayaran_ui(context.get('ui_pembayaran'),values['items'])
    source = duplikat.sumber_id(context.get('salinan_dari'))
    if action=='simpan_langsung':
        try:
            day = date.fromisoformat(values['tanggal'])
            with web._principal(session) as conn:
                simpan_dan_posting(conn,company,ident,revision,key,values,day)
            return RedirectResponse(f'{URL}/{ident}',status_code=303)
        except (ValueError, psycopg.errors.InvalidTextRepresentation, psycopg.errors.InvalidParameterValue,
                psycopg.errors.InvalidDatetimeFormat, psycopg.errors.DatetimeFieldOverflow, psycopg.errors.CheckViolation):
            note,status = 'Biaya belum disimpan. Periksa tanggal, penerima, akun, nominal, pajak dan jatuh tempo. Isian tetap tersedia.',422
        except (psycopg.errors.UniqueViolation, psycopg.errors.TooManyRows, psycopg.errors.RaiseException,
                psycopg.errors.DeadlockDetected, psycopg.errors.SerializationFailure, psycopg.errors.LockNotAvailable):
            note,status = 'Biaya belum disimpan: nomor, revisi, periode atau kunci permintaan tidak sesuai. Tidak ada perubahan sebagian. Isian tetap tersedia.',409
    elif action=='simpan':
        try:
            # Explicit save only; the DB routine validates shape, scope and replay. This legacy action remains draft-only.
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
            old_rows = values['items']
            values, focus = susun_item(values, action)
            payment_ui = susun_pembayaran(payment_ui,action,old_rows)
            if action=='tambah':
                values['items'][-1]['mode_bayar'] = 'terutang' if payment_ui['later'] else 'langsung'
        except DokumenTidakValid as exc:
            note, status = str(exc),422
    elif action in ('', 'periksa'):
        note = 'Periksa semua item sebelum menyimpan. Belum ada perubahan pada pembukuan.'
    preview = ''
    source_notice = ''
    with web._principal(session,read_snapshot=True) as conn:
        removed=removal.receipt(conn,ident)
        if removed:
            _fresh_payment_context(request,session)
            response=web._page('Biaya sudah dihapus','<section class="panel">'+_removed_markup(ident,removed)+'</section>',session)
            response.status_code=409
            response.headers['X-Lajur-Recovery']='document'
            return response
        choices = _choices(conn,values,q)
        if source:
            source_notice = _copy_notice(conn,source,_draft(conn,source))
        if action == 'periksa':
            try:
                result, labels = dokumen_biaya_preview.hitung(conn, values)
                preview = dokumen_biaya_preview.inline(result, labels)
                note = 'Perhitungan selesai. Isian belum disimpan dan belum diposting.'
            except (ValueError, DokumenTidakValid) as exc:
                note, status = 'Pratinjau belum tersedia. ' + str(exc), 422
    if source:
        with web._principal(session):
            pass
        if _ref(request)[:2] != session[:2]:
            raise HTTPException(409,'Perusahaan telah berubah. Buka kembali Biaya.')
    response = web._page('Biaya multibaris',_ui(request,session,ident,revision,key,values,choices,
                                                     focus=focus,error=note,q=q,preview=preview,payment_ui=payment_ui,source=source,source_notice=source_notice),session)
    response.status_code = status
    return response



@router.post(URL + '/{ident}/pratinjau')
async def preview_unsaved(request: Request, ident: UUID):
    values, context = await _body(request)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(_preview_unsaved,request,values,context,ident)


def _preview_unsaved(request,values,context,ident=None):
    session, revision, key, company = _identity(request,context)
    if context.get('aksi')!='periksa':
        raise HTTPException(422,'Pratinjau hanya menerima periksa isian.')
    state, message, html, status = 'valid','', '',200
    try:
        with web._principal(session,read_snapshot=True) as conn:
            if ident is not None and removal.receipt(conn,ident):
                _fresh_payment_context(request,session)
                return JSONResponse(dict(company=str(company),state='blocked',message='Biaya sudah dihapus.',href=URL+'/'+str(ident)),status_code=409,
                    headers={'Cache-Control':'no-store','X-Lajur-Recovery':'document'})
            result, labels = dokumen_biaya_preview.hitung(conn,values)
            html = dokumen_biaya_preview.inline(result,labels)
    except DokumenTidakValid as exc:
        state,message,status = 'invalid',str(exc),422
    except ValueError:
        state,message,status = 'invalid','Periksa format tanggal dan pilihan penerima/pajak setiap item.',422
    with web._principal(session):
        pass
    current = _ref(request)
    if current[:2] != session[:2]:
        raise HTTPException(409,'Perusahaan telah berubah. Buka kembali Biaya.')
    web._check_company(current,company)
    return JSONResponse(dict(company=str(company),state=state,message=message,html=html),status_code=status,
                        headers={'Cache-Control':'no-store'})


def _detail_items(conn, ident):
    if partial.installed(conn):
        return partial.execute(conn,"""SELECT i.urutan,i.nama_penerima,i.uraian,i.akun_lawan,
            i.dasar,i.ppn,i.jumlah,i.mode_bayar,i.jumlah-i.dibayar,i.akun_beban,i.tag,i.data_pajak
            FROM lajur.item_dokumen_biaya i WHERE i.dokumen_id=%s ORDER BY i.urutan""",(ident,)).fetchall()
    no_reversal = ''
    if koreksi_item_gate.installed(conn):
        no_reversal = ''' AND NOT EXISTS (SELECT FROM lajur.koreksi_pembayaran_item k
                            WHERE (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id))'''
    return partial.execute(conn,'''SELECT i.urutan,i.nama_penerima,i.uraian,i.akun_lawan,
        i.dasar,i.ppn,i.jumlah,i.mode_bayar,
        i.jumlah-coalesce((SELECT sum(p.jumlah) FROM lajur.pembayaran_item_biaya p
            WHERE (p.perusahaan_id,p.dokumen_id,p.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)'''
            +no_reversal+'''),0)
        ,i.akun_beban,i.tag,i.data_pajak
        FROM lajur.item_dokumen_biaya i WHERE i.dokumen_id=%s ORDER BY i.urutan''',(ident,)).fetchall()


def _riwayat_bayar(conn, ident):
    if partial.installed(conn):
        return partial.execute(conn,history_sql("""SELECT p.jurnal_id,i.urutan,p.tanggal,p.akun_kas,p.jumlah,
            k.jurnal_id,k.tanggal,k.alasan,p.diminta_dokumen_id,c.dokumen_id
            FROM lajur.item_dokumen_biaya i JOIN lajur.pembayaran_item_biaya p
              ON (p.perusahaan_id,p.dokumen_id,p.urutan)=(i.perusahaan_id,i.jangkar_dokumen_id,i.jangkar_urutan)
            LEFT JOIN lajur.koreksi_pembayaran_item k ON (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)
            LEFT JOIN lajur.konteks_pembayaran_biaya c ON (c.perusahaan_id,c.jurnal_id)=(k.perusahaan_id,k.jurnal_id)
            WHERE i.dokumen_id=%s ORDER BY p.tanggal DESC,p.jurnal_id LIMIT 101""",'bayar_page'),(ident,list_offset(list_page('bayar_page')))).fetchall()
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
    return conn.execute(history_sql(sql,'bayar_page'),(ident,list_offset(list_page('bayar_page')))).fetchall()


def _version_data(conn,ident):
    meta=koreksi_dokumen.info(conn,ident)
    return dict(version=meta,versions=koreksi_dokumen.history(conn,meta['akar']) if meta else ())


REMOVAL_STYLES='<style>.hapus-audit{min-width:0;overflow-wrap:anywhere}.hapus-audit h2,.hapus-audit p,.hapus-audit li{overflow-wrap:anywhere}</style>'


def _removed_markup(ident,receipt):
    from .tampilan_tanggal import waktu_tampil
    return REMOVAL_STYLES+'<div class="hapus-audit"><p role="status"><strong>Biaya sudah dihapus.</strong> Tidak menjadi biaya atau utang aktif.</p><p>'+escape(waktu_tampil(receipt[1]))+'</p><p>Catatan: '+escape(receipt[2] or '—')+'</p><p><a href="'+URL+'/'+str(ident)+'/hapus/riwayat">Lihat riwayat penghapusan</a></p></div>'


def _version_markup(meta,versions):
    if not meta:return ''
    html='<section class="panel"><h2>Versi '+str(meta['versi'])+'</h2>'
    if meta.get('dihapus'):
        html+=_removed_markup(meta['id'],meta['dihapus'])
    elif meta['pengganti']:
        html+='<p role="status">Versi ini sudah diganti dan tidak lagi menjadi utang aktif.</p><a class="action" href="'+URL+'/'+str(meta['terbaru'])+'">Buka versi terbaru</a>'
    elif koreksi_dokumen_gate.enabled():
        html+=('<a class="action" href="'+URL+'/'+str(meta['id'])+'/ubah">Ubah biaya</a>' if meta['boleh_ubah'] else '<p>'+escape(meta['alasan_blokir'])+'</p>')
    if not meta.get('dihapus') and not meta['pengganti'] and removal.enabled():
        html+='<p><a href="'+URL+'/'+str(meta['id'])+'/hapus">Hapus</a></p>'
    if versions:
        html+='<h3>Riwayat versi</h3><p><a href="'+URL+'/'+str(meta['akar'])+'">Buka versi 1</a></p><ol>'
        for version,source,target,reverse,day,reason,when,actor,physical,journal in versions[:list_size()]:
            html+='<li><a href="'+URL+'/'+str(target)+'">Versi '+str(version)+'</a> · '+escape(reason)+'<br>Dicatat '+'<time datetime="'+escape(when.isoformat(),quote=True)+'">'+when.astimezone(ZoneInfo('Asia/Jakarta')).strftime('%d-%m-%Y %H:%M')+' WIB</time> · tanggal pembukuan '+tanggal_tampil(day)+'<br><a href="/jurnal/'+str(reverse)+'">Jurnal pembalik</a> · <a href="/jurnal/'+str(journal)+'">Jurnal pengganti</a></li>'
        html+='</ol>'+history_controls(versions,'versi_page','Versi biaya per halaman')+'<details><summary>Identitas pencatatan</summary><p>Nomor fisik versi ini: '+escape(meta['nomor_fisik'])+'</p></details>'
    return html+'</section>'


def _posted_detail(conn,row,ident):
    from .nomor_jurnal import labels
    history=_riwayat_bayar(conn,ident)
    numbers=labels(conn,[row[5]]+[j for r in history[:list_size()] for j in (r[0],r[5])])
    return _posted(row,ident,_detail_items(conn,ident),history,numbers=numbers,**_version_data(conn,ident))


def _posted(row, ident, items, history, *, version=None, versions=(),numbers=None):
    numbers=numbers or {}
    deleted=bool(version and version.get('dihapus'))
    superseded=deleted or bool(version and version['pengganti'])
    entries = []
    for no,nama,uraian,akun,dasar,ppn,jumlah,mode,sisa,*snapshot in items:
        status = 'Nilai historis · biaya dihapus' if deleted else 'Nilai historis · versi sudah diganti' if superseded else ('Dibayar langsung' if mode=='langsung' else ('Lunas' if sisa==0 else ('Dibayar sebagian' if sisa<jumlah else 'Belum dibayar'))+f' · Sisa {kas_bank.rupiah(sisa)}')
        action = (f' · <a href="{URL}/{ident}/item/{no}/bayar">Catat pembayaran item {no}</a>'
                  if mode=='terutang' and sisa>0 and not superseded else '')
        expense, tags, tax = snapshot if snapshot else ('—', [], None)
        tax_info = '<p>Tanpa PPN</p>'
        if tax:
            treatment = 'PPN Masukan' if tax.get('pencatatan') == 'masukan' else 'PPN menjadi biaya'
            tax_info = ('<details><summary>Dasar PPN · '+escape(treatment)+'</summary>'
                        '<dl><div><dt>Tarif tersimpan</dt><dd>'+escape(str(tax.get('tarif','—')))+'%</dd></div>'
                        '<div><dt>Versi berlaku mulai</dt><dd>'+escape(tanggal_tampil(tax.get('mulai','—')))+'</dd></div>'
                        '<div><dt>Metode</dt><dd>'+escape(str(tax.get('metode','—')))+'</dd></div>'
                        '<div><dt>Rujukan</dt><dd>'+escape(str(tax.get('dasar_hukum','—')))+'</dd></div>'
                        '<div><dt>Referensi bukti</dt><dd>'+escape(str(tax.get('referensi_bukti','—')))+'</dd></div></dl></details>')
        entries.append(f'<li class="review-item"><h3>Item {no} · {escape(nama)}</h3>'
                       f'<p>{escape(uraian)}</p><dl><div><dt>Akun beban</dt><dd>{escape(expense)}</dd></div>'
                       f'<div><dt>{"Rekening pembayaran" if mode=="langsung" else "Akun utang"}</dt><dd>{escape(akun)}</dd></div>'
                       f'<div><dt>Nilai sebelum PPN</dt><dd>{kas_bank.rupiah(dasar)}</dd></div>'
                       f'<div><dt>PPN</dt><dd>{kas_bank.rupiah(ppn)}</dd></div>'
                       f'<div><dt>Total item</dt><dd>{kas_bank.rupiah(jumlah)}</dd></div>'
                       f'<div><dt>Tag</dt><dd>{escape(", ".join(tags) or "—")}</dd></div></dl>'
                       f'<p>{status}{action}</p>'+tax_info+'</li>')
    payments = []
    for payment,no,day,account,amount,reverse,rev_day,reason,*intent in history[:list_size()]:
        operation = ''
        if reverse:
            operation = f' · <a href="/jurnal/{reverse}">Dibalik {tanggal_tampil(rev_day)}'+(' · '+escape(numbers[reverse]) if reverse in numbers else '')+f'</a>: {escape(reason)}'
        elif koreksi_item_gate.enabled() and not superseded:
            operation = f' · <a href="{URL}/{ident}/pembayaran/{payment}/koreksi">Koreksi pembayaran item {no}</a>'
        if intent:
            operation+=' · <a href="'+URL+'/'+str(intent[0])+'">Versi saat pembayaran dicatat</a>'
            if len(intent)>1 and intent[1]:operation+=' · <a href="'+URL+'/'+str(intent[1])+'">Versi saat pembalik dicatat</a>'
        payments.append(f'<li>Item {no} · {tanggal_tampil(day)} · {escape(account)} · {kas_bank.rupiah(amount)} · '
                        f'<a href="/jurnal/{payment}">'+escape(numbers.get(payment,'Jurnal pembayaran'))+f'</a>{operation}</li>')
    timeline = '<section class="panel"><h2>Riwayat pembayaran</h2><ul>'+''.join(payments)+'</ul>'+history_controls(history,'bayar_page','Pembayaran per halaman')+'</section>'
    total = sum(item[6] for item in items)
    remaining = sum(item[8] for item in items if item[7]=='terutang')
    return (dokumen_biaya_preview.STYLES+_version_markup(version,versions)+duplikat.actions(ident,historical=superseded)+f'<section class="panel expense-review"><h2>{escape(version["nomor_akar"] if version else row[0])}</h2><p>Sudah diposting untuk {tanggal_tampil(row[1])}.</p>'
            f'<p>Referensi: {escape(row[2] or "—")}</p><p><strong>Total {kas_bank.rupiah(total)}</strong>'+(' · Nilai historis; biaya sudah dihapus.' if deleted else ' · Nilai historis; utang aktif ada pada versi terbaru.' if superseded else f' · Sisa utang tercatat {kas_bank.rupiah(remaining)}')+'</p>'
            '<p class="muted">Sisa mencakup seluruh pembayaran dan pembalik yang tercatat, termasuk yang bertanggal kemudian. Gunakan laporan untuk saldo pada tanggal tertentu.</p>'
            f'<p><a href="/jurnal/{row[5]}">'+escape(numbers.get(row[5],'Lihat jurnal'))+'</a> · '
            f'<a href="{URL}/laporan">Saldo utang per penerima</a></p>'
            '<ol class="biaya-posted-items review-items">'+''.join(entries)+'</ol></section>'+timeline)


@router.get(URL + '/{ident}/posting')
def posting_confirm(request: Request, ident: UUID):
    session = _ref(request)
    back = f'<p><a href="{URL}/{ident}">Kembali untuk mengubah draf</a> · <a href="/biaya">Batal</a></p>'
    key = uuid4()
    def load():
        with web._principal(session,read_snapshot=True) as conn:
            row = _draft(conn,ident)
            if not row:
                return '<p role="alert">Draf tidak tersedia pada perusahaan ini.</p>'
            if row[5] is not None:
                return _posted_detail(conn,row,ident)
            if removal.receipt(conn,ident):
                return '<section class="panel"><h2>Biaya sudah dihapus</h2><a href="/biaya">Kembali ke Biaya</a></section>'
            values = dict(nomor=row[0],tanggal=row[1].isoformat(),referensi=row[2],items=row[3])
            try:
                result, labels = dokumen_biaya_preview.hitung(conn,values)
            except (ValueError,DokumenTidakValid) as exc:
                return '<section class="panel"><h2>Posting belum tersedia</h2><p role="alert">'+escape(str(exc))+'</p><p>Perbaiki dan simpan draf sebelum meninjau kembali.</p></section>'
        return (f'<p>Hanya versi tersimpan revisi {row[4]} yang diposting. Akun, pajak dan periode diperiksa kembali saat posting.</p>'
                + dokumen_biaya_preview.ringkasan(result,labels,saved=True)
                + f'<form method="post" action="{URL}/{ident}/posting">'
                + web._hidden(request.cookies.get('lajur_csrf','')) + web._company_hidden(session)
                + _hidden('request_key',key) + _hidden('revisi',row[4])
                + '<button type="submit">Posting draf Biaya</button></form>')
    return web._stream_page('Periksa draf tersimpan',session,request,load,
                            dokumen_biaya_preview.scaffold(),fixed=back)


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



def _payment_context_markup(meta,ordinal):
    """Display the authorized document context without introducing form inputs or queries."""
    label=(f"Biaya {meta['nomor_akar']} · Versi {meta['versi']} · Item {ordinal}" if meta else f"Item {ordinal}")
    return '<p id="expense-payment-context" data-expense-payment-context style="overflow-wrap:anywhere"><strong>'+escape(label)+'</strong></p>'


def _fresh_payment_context(request,session):
    with web._principal(session):
        pass
    current=_ref(request)
    if current[:2]!=session[:2]:
        raise HTTPException(409,'Akses atau perusahaan berubah. Buka kembali Biaya.')


def _pay_form(request,session,ident,ordinal,key,values=None,error=''):
    values = values or {}
    with web._principal(session,read_snapshot=True) as conn:
        meta=koreksi_dokumen.info(conn,ident)
        superseded=bool(meta and (meta['pengganti'] or meta.get('dihapus')))
        item = None if superseded else next((x for x in _detail_items(conn,ident) if x[0]==ordinal and x[7]=='terutang'),None)
        accounts = [] if superseded else [(code,name) for code,name,kind in conn.execute(kas_bank.PILIHAN).fetchall() if kind=='aset']
    _fresh_payment_context(request,session)
    if superseded:
        return web._page('Biaya sudah dihapus' if meta.get('dihapus') else 'Versi sudah diganti',_version_markup(meta,()),session)
    if item is None:
        raise HTTPException(404,'Item terutang tidak tersedia.')
    context=_payment_context_markup(meta,ordinal)
    history = f'<a href="{URL}/{ident}">Kembali ke dokumen</a>'
    if item[8]<=0:
        return web._page('Item sudah lunas',context+history,session)
    def txt(value):
        return escape(str(value), quote=True)
    options = ''.join(f'<option value="{txt(code)}"'+(' selected' if values.get('rekening')==code else '')
                      +f'>{txt(code)} · {txt(name)}</option>' for code,name in accounts)
    current_day = values.get('tanggal',biaya_terutang.hari_ini().isoformat())
    error_html = f'<p role="alert" autofocus tabindex="-1">{txt(error)}</p>' if error else ''
    body = (context+f'<p>{history}</p><p>{txt(item[1])} · {txt(item[2])} · Sisa tercatat {kas_bank.rupiah(item[8])}</p>'
            '<p>Hanya mencatat pembayaran yang sudah dilakukan. Tidak memindahkan uang.</p>'
            + error_html + f'<form method="post" aria-describedby="expense-payment-context" action="{URL}/{ident}/item/{ordinal}/bayar">'
            + web._hidden(request.cookies.get('lajur_csrf','')) + web._company_hidden(session) + _hidden('request_key',key)
            + f'<label>Tanggal pembayaran<input name="tanggal" type="date" required value="{txt(current_day)}"></label>'
            + '<label for="expense-pay-account">Dibayar dari</label><select id="expense-pay-account" name="rekening" required><option value="">Pilih rekening</option>'
            + options + '</select><label>Jumlah pembayaran (Rp)'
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
        meta=koreksi_dokumen.info(conn,ident)
        superseded=bool(meta and (meta['pengganti'] or meta.get('dihapus')))
        if superseded:row=None
        elif partial.installed(conn):
            row=partial.execute(conn,'''SELECT i.urutan,p.tanggal,p.akun_kas,p.jumlah,i.nama_penerima,k.jurnal_id
             FROM lajur.item_dokumen_biaya i JOIN lajur.pembayaran_item_biaya p
              ON (p.perusahaan_id,p.dokumen_id,p.urutan)=(i.perusahaan_id,i.jangkar_dokumen_id,i.jangkar_urutan)
             LEFT JOIN lajur.koreksi_pembayaran_item k ON (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)
             WHERE (i.dokumen_id,p.jurnal_id)=(%s,%s)''',(ident,payment)).fetchone()
        else:
            row=partial.execute(conn,'''SELECT p.urutan,p.tanggal,p.akun_kas,p.jumlah,i.nama_penerima,k.jurnal_id
           FROM lajur.pembayaran_item_biaya p JOIN lajur.item_dokumen_biaya i
             ON (i.perusahaan_id,i.dokumen_id,i.urutan)=(p.perusahaan_id,p.dokumen_id,p.urutan)
           LEFT JOIN lajur.koreksi_pembayaran_item k
             ON (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)
           WHERE (p.dokumen_id,p.jurnal_id)=(%s,%s)''',(ident,payment)).fetchone()
    _fresh_payment_context(request,session)
    if superseded:
        return web._page('Biaya sudah dihapus' if meta.get('dihapus') else 'Versi sudah diganti',_version_markup(meta,()),session)
    if not row:
        raise HTTPException(404,'Pembayaran tidak tersedia.')
    no,day,bank,amount,payee,reversal=row
    back=_payment_context_markup(meta,no)+f'<p><a href="{URL}/{ident}">Kembali ke dokumen</a></p>'
    if reversal:
        return web._page('Pembayaran sudah dibalik',
                         back+f'<p><a href="/jurnal/{reversal}">Lihat jurnal balik</a></p>',session)
    def txt(x):
        return escape(str(x),quote=True)
    notice=f'<p role="alert" tabindex="-1" autofocus>{txt(error)}</p>' if error else ''
    chosen=values.get('tanggal',max(day,biaya_terutang.hari_ini()).isoformat())
    body=(back+f'<p>Item {no} · {txt(payee)} · {kas_bank.rupiah(amount)} dari {txt(bank)} pada {tanggal_tampil(day)}.</p>'
         f'<p><a href="/jurnal/{payment}">Lihat jurnal pembayaran asli</a></p>'
         '<p>Koreksi membuat jurnal balik dan membuka kembali utang item ini pada tanggal yang dipilih. '
         'Catatan awal tetap ada. Ini tidak mengembalikan dana di bank.</p>'
         +notice+f'<form method="post" aria-describedby="expense-payment-context" action="{URL}/{ident}/pembayaran/{payment}/koreksi">'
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

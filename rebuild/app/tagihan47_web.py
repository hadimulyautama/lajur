"""Company-scoped goods-invoice HTTP adapter; one writer transaction per Save.

Legacy31 receives its unchanged FormData until the complete package is installed.
No GET/preview adopts documents or allocates numbers, stock, cash or journals.
"""
from . import penjualan47_preview as preview_tx
from importlib import import_module
from uuid import UUID
from decimal import Decimal
import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from . import tagihan47 as dispatch, tagihan47_read as read, tagihan47_form as form
from . import tagihan47_tampilan as editor, tagihan47_detail as detail_view
from . import penjualan_barang_web as legacy, persediaan_gate, web
from . import list_paging as paging, penjualan_navigasi as sales
from .penjualan_kontrak47 import BASE, Invalid
from .produk_web import _browser_form, text
from .persediaan_forms import checked_json, response_page
from .komersial_tampilan import hidden, textarea

router = APIRouter()
PAUSED = 'Penyimpanan sedang dijeda. Isian dan identitas permintaan tetap; tidak ada permintaan baru dibuat.'


def _gate():
    # Missing/unverified release metadata is never interpreted as permission.
    try:
        return import_module('.penjualan47_gate', __package__)
    except ImportError:
        raise HTTPException(503, 'Paket Penjualan belum dapat diverifikasi.') from None


def _session(request):
    if not persediaan_gate.enabled():
        raise HTTPException(404, 'Tidak tersedia.')
    return web._session(request)


def _installed(conn):
    gate = _gate()
    installed = gate.installed(conn)
    if installed and not gate.ready(conn):
        raise HTTPException(503, 'Paket Penjualan belum siap. Tidak ada perubahan disimpan.')
    if not installed and gate.configured():
        raise HTTPException(503, 'Aktivasi Penjualan belum lengkap. Tidak ada perubahan disimpan.')
    return installed


def _present(active):
    with web._principal(active, read_snapshot=True) as conn:
        return _installed(conn)


def _authorize(request, active, values):
    web._csrf(request, active, values['csrf'])
    web._check_company(active, dispatch.ident(values['company'], 'company'))


async def browser_form(request: Request):
    # Legacy transport is passed through exactly; parsing happens after release
    # detection, never before a fallback to the existing router.
    return await _browser_form(request, max(form.MAX_CONTROLS, legacy.domain.MAX_CONTROLS))


def _problem(exc):
    if isinstance(exc, Invalid):
        return 422, dict(field=exc.field, message=str(exc))
    if isinstance(exc, HTTPException):
        return exc.status_code, dict(message=str(exc.detail))
    if isinstance(exc, psycopg.errors.NoDataFound):
        return 404, dict(message='Dokumen tidak tersedia di perusahaan ini atau hak telah berubah.')
    if isinstance(exc, (psycopg.errors.InvalidParameterValue, psycopg.errors.TooManyRows)):
        return (422 if isinstance(exc, psycopg.errors.InvalidParameterValue) else 409), dict(message=exc.diag.message_primary or 'Periksa isian dan versi dokumen.')
    if isinstance(exc, psycopg.errors.UniqueViolation):
        return 409, dict(message='Identitas sudah digunakan. Periksa hasil dengan kunci yang sama.')
    if isinstance(exc, (psycopg.errors.CheckViolation, psycopg.errors.ForeignKeyViolation,
                        psycopg.errors.InvalidTextRepresentation, psycopg.errors.NumericValueOutOfRange)):
        return 422, dict(message='Periksa produk, akun, satuan, saldo sumber dan periode. Tidak ada perubahan disimpan.')
    return 503, dict(message='Hasil belum dapat dipastikan. Isian dan kunci tetap; periksa hasil sebelum mencoba lagi.')


def _require_present(active):
    if not _present(active):
        raise HTTPException(404, 'Aksi ini belum tersedia.')


def _header(action=None):
    return sales.header('barang', action=action)


def _load_record(conn, ident, revision=None):
    record = read.source(conn, ident, revision=revision)
    if not record:
        raise HTTPException(404, 'Faktur Barang tidak tersedia di perusahaan ini.')
    return record


def _actions(conn, record):
    record = dict(record)
    path = BASE+'/'+str(record['id'])
    historical = record.get('historical') or record.get('aksi') in ('hapus', 'balik')
    record['actions'] = dict(edit=path+'/ubah', delete=path+'/hapus', duplicate=path+'/duplikat',
        receive=path+'/penerimaan/baru', allocate=path+'/alokasi-dp/baru', **{'return':path+'/retur/baru'})
    record['can_duplicate'] = not historical and bool(record.get('editor_isian'))
    if historical:
        record.update(can_edit=False, can_delete=False, can_receive=False, can_allocate=False, can_return=False)
        return record
    remaining = int(record.get('sisa_minor',0))
    record['can_receive'] = remaining>0
    if not record['can_receive']:record['receive_blocked_reason']='Tidak ada sisa piutang untuk menerima pembayaran baru.'
    from . import pemesanan_dp47_read as advances
    available_dp = advances.summary(conn,record['pesanan_id'])['tersedia_minor'] if remaining>0 and record.get('pesanan_id') else 0
    record['can_allocate'] = available_dp>0
    if not record['can_allocate']:record['allocate_blocked_reason']='Tidak ada DP tersedia untuk pesanan ini atau piutang sudah selesai.'
    try:
        with conn.transaction():
            sources = read.api.request(conn,'sumber_retur_tagihan53',dict(tagihan=dispatch.ident(record['id'])))
        record['can_return'] = any(Decimal(str(row['jumlah_tersisa']))>0 for row in sources)
        if not record['can_return']:record['return_blocked_reason']='Tidak ada sisa barang yang dapat diretur dari tagihan ini.'
    except psycopg.errors.TooManyRows as exc:
        # Expected P0003 business hold, e.g. legacy cost provenance missing.
        # Permission/invariant failures are NOT converted into zero stock.
        record['can_return'] = False
        _, error = _problem(exc)
        record['return_blocked_reason'] = error['message']
    # Ubah opens a form; an invalid old account may be exactly what needs fixing.
    # Do not equate rejection of unchanged old values with no possible edit.
    # Periods stay private and are checked by the form's authorized preview and
    # fresh locked writer, including when a closed period prevents Save.
    row = conn.execute('SELECT EXISTS(SELECT FROM lajur.retur_penjualan47 WHERE sasaran_piutang_id=%s)', (dispatch.ident(record['sasaran_id']),)).fetchone()
    has_return = bool(row and row[0])
    record['can_edit'] = bool(record.get('editor_isian')) and not has_return
    if has_return:
        record['edit_blocked_reason'] = 'Ada riwayat retur; koreksi lintas dependensi belum tersedia. Fakta transaksi tetap utuh.'
    elif not record['can_edit']:
        record['edit_blocked_reason'] = 'Isian asal belum tersedia untuk koreksi.'
    else:
        record['edit_discovery_note'] = 'Ubah membuka formulir. Akun, nilai dan periode diperiksa pada pratinjau sebelum Simpan.'
    # Exact shared eligibility also checks the real physical leaf and payments.
    # A savepoint contains a business rejection without aborting the read page.
    try:
        with conn.transaction():
            dispatch.preview_delete_invoice(conn, record['id'], record['revisi'], 'Pemeriksaan kelayakan Hapus dari detail.')
        record['can_delete'] = True
    except (Invalid, psycopg.Error) as exc:
        _, error = _problem(exc)
        record['can_delete'] = False
        record['delete_blocked_reason'] = error['message']
    return record


@router.get(BASE)
def listing(request: Request, page: int=1, q: str='', status: str=''):
    active = _session(request)
    from .sales_documents_web import shell
    workspace=shell(request,active,'barang')
    if workspace is not None:return workspace
    if not _present(active):
        return legacy.listing(request, page)
    def load():
        with web._principal(active, read_snapshot=True) as conn:
            if not _installed(conn):
                raise HTTPException(503, 'Pembacaan belum siap.')
            records = read.listing(conn, page, q, status)
        filters = ('<form class="sales-search" method="get" action="'+BASE+'"><label>Cari nomor atau referensi<input name="q" maxlength="160" value="'+text(q)+'"></label><label>Status<select name="status">'+''.join('<option value="'+value+'"'+(' selected' if status==value else '')+'>'+label+'</option>' for value,label in (('', 'Semua'),('belum_dibayar','Belum dibayar'),('sebagian','Sebagian'),('lunas','Lunas'),('kredit_pelanggan','Kredit pelanggan'),('dihapus','Dihapus')) )+'</select></label><button>Cari</button></form>')
        return detail_view.listing(records[:paging.size()], paging.controls(BASE, page, len(records)>paging.size(), dict(q=q,status=status), count=len(records)), filters)
    return web._stream_page('Faktur Barang', active, request, load, '<section class="panel" aria-busy="true"><h2>Faktur Barang</h2><p>Memuat daftar dan saldo…</p></section>', fixed=_header((BASE+'/baru','Tambah Faktur Barang')))


@router.get(BASE+'/pilihan')
def choices(request: Request, company: UUID, jenis: str, q: str='', selected: str='', page: int=1):
    active = _session(request); web._check_company(active, company)
    if not _present(active):
        return legacy.choices(request, company, jenis, q, selected, page)
    try:
        chosen = tuple(selected.split(',')) if selected else ()
        with web._principal(active, read_snapshot=True) as conn:
            if not _installed(conn): raise HTTPException(503, 'Pilihan belum siap.')
            result = read.choices(conn, jenis, q, chosen, page, bounded=True)
        return checked_json(request, active, result)
    except (Invalid, psycopg.Error) as exc:
        code,error = _problem(exc); return checked_json(request, active, dict(error=error['message']), code)


@router.get(BASE+'/baru')
def new(request: Request):
    active = _session(request)
    if not _present(active): return legacy.new(request)
    source_keys = [key for key in ('sumber','pengiriman') if key in request.query_params]
    if len(source_keys)>1 or set(request.query_params)-{'sumber','pengiriman'}:
        raise HTTPException(422,'Pilih parameter sumber Pengiriman yang sah.')
    sources = request.query_params.getlist(source_keys[0]) if source_keys else []
    if sources and (len(sources)>40 or len(set(sources))!=len(sources)):
        raise HTTPException(422,'Pilih paling banyak 40 versi Pengiriman yang berbeda.')
    try: sources = [dispatch.ident(value,'pengiriman') for value in sources]
    except Invalid as exc: raise HTTPException(422,str(exc)) from None
    values = form.initial(active, request); ident = dispatch.ident(values['ident'])
    def load():
        with web._principal(active, read_snapshot=True) as conn:
            if not _installed(conn): raise HTTPException(503, 'Formulir belum siap.')
            if sources:
                resolved = read.values_from_shipments(conn,sources,active,request)
                resolved['ident'] = str(ident)
                values.update(resolved)
            options = read.options(conn, values)
        return editor.editor(ident, values, options, writable=_gate().configured())
    return web._stream_page('Tambah Faktur Barang', active, request, load, editor.editor(ident, values, loading=True), fixed=_header())


@router.get(BASE+'/status/{key}')
def status(request: Request, key: UUID):
    active = _session(request)
    if not _present(active): return legacy.status(request, key)
    with web._principal(active, read_snapshot=True) as conn:
        if not _installed(conn): raise HTTPException(503, 'Hasil belum dapat diperiksa.')
        result = read.receipt(conn, key, active[0])
    body = '<section class="panel"><h2>Hasil penyimpanan</h2>'
    if result and result['jenis']=='tagihan':
        body += '<p>Faktur tersimpan. Jangan membuat permintaan baru.</p><a href="'+BASE+'/'+text(result['id'])+'">Buka hasil</a>'
    else:
        body += '<p>Belum ditemukan hasil Faktur untuk kunci ini. Ini belum membuktikan permintaan yang berjalan gagal. Pertahankan isian dan kunci yang sama.</p>'
    return response_page('Hasil Faktur Barang', _header()+body+'</section>', active, request=request)


def _editor_response(request, active, ident, values, *, snapshot=None, error='', code=200, uncertain=False):
    options = {}
    if not uncertain:
        try:
            with web._principal(active, read_snapshot=True) as conn:
                if _installed(conn): options = read.options(conn, values)
        except (Invalid, psycopg.Error, HTTPException): pass
    return response_page('Periksa Faktur Barang' if error else 'Faktur Barang', _header()+editor.editor(ident, values, options, snapshot=snapshot, error=error, writable=_gate().configured(), uncertain=uncertain), active, code, request=request)


@router.post(BASE+'/simpan/{ident}/pratinjau')
def preview(request: Request, ident: UUID, data=Depends(browser_form)):
    active = _session(request)
    if not _present(active): return legacy.preview(request, ident, data)
    try:
        values = form.parse(data); values['ident'] = str(ident); _authorize(request, active, values)
        if not _gate().configured(): raise HTTPException(503, PAUSED)
        with preview_tx.connection(active) as conn:
            if not _installed(conn): raise HTTPException(503, 'Dampak belum siap.')
            snapshot,fp = dispatch.preview_invoice(conn, ident, values)
        return checked_json(request, active, dict(snapshot=snapshot, fingerprint=fp))
    except (Invalid, psycopg.Error, HTTPException, ValueError) as exc:
        code,error = _problem(exc)
        return checked_json(request, active, dict(error=error['message'], field=error.get('field','')), code)


@router.post(BASE+'/simpan/{ident}')
def save(request: Request, ident: UUID, data=Depends(browser_form)):
    active = _session(request)
    if not _present(active): return legacy.save(request, ident, data)
    try:
        values = form.parse(data); values['ident'] = str(ident)
    except Invalid as exc: raise HTTPException(422, str(exc)) from None
    _authorize(request, active, values)
    attempted = False; snapshot = None
    try:
        if values['aksi']=='hitung':
            if not _gate().configured(): raise HTTPException(503, PAUSED)
            with preview_tx.connection(active) as conn:
                if not _installed(conn): raise HTTPException(503, 'Dampak belum siap.')
                snapshot,values['fingerprint'] = dispatch.preview_invoice(conn, ident, values)
        else:
            with web._principal(active) as conn:
                if not _installed(conn): raise HTTPException(503, 'Penyimpanan belum siap.')
                known = read.receipt(conn, values['permintaan'], active[0])
                if not known and not _gate().configured(): raise HTTPException(503, PAUSED)
                attempted = True
                dispatch.save_invoice(conn, ident, values)
            # Context exit above has committed before reporting success.
            return RedirectResponse(BASE+'/'+str(ident), status_code=303)
    except Exception as exc:
        if isinstance(exc, HTTPException) and exc.status_code not in (409,422,503): raise
        code,error = _problem(exc)
        uncertain = attempted and code==503 and not isinstance(exc, (psycopg.errors.ActiveSqlTransaction, psycopg.errors.ReadOnlySqlTransaction))
        if not uncertain: values['fingerprint']=''
        return _editor_response(request, active, ident, values, snapshot=snapshot, error=error, code=code, uncertain=uncertain)
    return _editor_response(request, active, ident, values, snapshot=snapshot)


@router.get(BASE+'/{ident}/ubah')
def edit(request: Request, ident: UUID):
    active = _session(request); _require_present(active)
    def load():
        with preview_tx.connection(active) as conn:
            if not _installed(conn): raise HTTPException(503, 'Formulir belum siap.')
            record = _actions(conn, _load_record(conn, ident))
            if not record['can_edit']: raise HTTPException(409, record.get('edit_blocked_reason','Dokumen hanya dapat dibaca.'))
            values = form.initial(active, request, read.editor_record(record))
            options = read.options(conn, values)
        return editor.editor(ident, values, options, writable=_gate().configured())
    return web._stream_page('Ubah Faktur Barang', active, request, load, '<section class="panel" aria-busy="true"><h2>Ubah Faktur Barang</h2><p>Memuat versi dan rincian asal…</p></section>', fixed=_header())


@router.get(BASE+'/{ident}/duplikat')
def duplicate(request: Request, ident: UUID):
    active = _session(request); _require_present(active)
    with web._principal(active, read_snapshot=True) as conn:
        if not _installed(conn): raise HTTPException(503, 'Formulir belum siap.')
        record = _load_record(conn, ident)
        values = form.initial(active, request, read.editor_record(record), duplicate=True)
        options = read.options(conn, values)
    return response_page('Duplikat Faktur Barang', _header()+editor.editor(values['ident'], values, options, writable=_gate().configured()), active, request=request)


def _delete_values(data):
    pairs = list(data.multi_items()); values = dict(pairs)
    fields = {'csrf','company','permintaan','revisi','fingerprint','aksi','alasan'}
    if len(pairs)!=len(fields) or set(values)!=fields or any(type(v)is not str for _,v in pairs):
        raise Invalid('dokumen','Kolom konfirmasi Hapus tidak sah.')
    dispatch.ident(values['permintaan'],'permintaan'); dispatch.ident(values['company'],'company'); dispatch.revision(values['revisi'])
    if values['aksi'] not in ('hitung','simpan'): raise Invalid('aksi','Tindakan tidak sah.')
    if values['fingerprint']: dispatch.fingerprint(values['fingerprint'])
    return values


def _delete_page(request, active, ident, values, snapshot=None, error='', code=200, uncertain=False):
    controls = ''.join(hidden(key, values.get(key,'')) for key in ('csrf','company','permintaan','revisi','fingerprint'))
    body = '<section class="panel"><h2>Hapus Faktur Barang</h2><p>Faktur dikeluarkan dari transaksi aktif dengan pembalikan berjejak. Transaksi dan jurnal asal tetap tercatat. Tidak mencatat pengembalian uang.</p>'
    if error: body += '<p role="alert">'+text(error)+'</p>'
    if uncertain: body += '<p>Hasil belum pasti. Pertahankan kunci dan periksa hasil sebelum mencoba lagi.</p><a href="'+BASE+'/status/'+text(values['permintaan'])+'">Periksa hasil</a>'
    body += '<form method="post" action="'+BASE+'/'+str(ident)+'/hapus">'+controls+'<fieldset'+(' disabled' if uncertain or not _gate().configured() else '')+'>'+textarea('alasan','Alasan Hapus',values.get('alasan',''),1000).replace('<textarea ','<textarea required ')+editor.impact(snapshot)+'<button name="aksi" value="hitung">Tinjau dampak</button><button name="aksi" value="simpan"'+(' disabled' if not snapshot or not values.get('fingerprint') else '')+'>Hapus Faktur</button></fieldset><a href="'+BASE+'/'+str(ident)+'">Batal</a></form></section>'
    return response_page('Hapus Faktur Barang', _header()+body, active, code, request=request)


@router.get(BASE+'/{ident}/hapus')
def delete_confirmation(request: Request, ident: UUID):
    active = _session(request); _require_present(active)
    with preview_tx.connection(active) as conn:
        if not _installed(conn): raise HTTPException(503, 'Konfirmasi belum siap.')
        record = _actions(conn, _load_record(conn, ident))
    if not record['can_delete']: raise HTTPException(409, record.get('delete_blocked_reason','Dokumen tidak dapat dihapus.'))
    from uuid import uuid4
    values = dict(csrf=request.cookies.get('lajur_csrf',''),company=str(active[1]),permintaan=str(uuid4()),revisi=str(record['revisi']),fingerprint='',alasan='')
    return _delete_page(request, active, ident, values)


@router.post(BASE+'/{ident}/hapus')
def delete(request: Request, ident: UUID, data=Depends(browser_form)):
    active = _session(request); _require_present(active)
    try: values = _delete_values(data)
    except Invalid as exc: raise HTTPException(422,str(exc)) from None
    _authorize(request, active, values); attempted=False; snapshot=None
    try:
        if values['aksi']=='hitung':
            if not _gate().configured(): raise HTTPException(503, PAUSED)
            with preview_tx.connection(active) as conn:
                if not _installed(conn): raise HTTPException(503, 'Dampak belum siap.')
                snapshot,values['fingerprint'] = dispatch.preview_delete_invoice(conn,ident,values['revisi'],values['alasan'])
        else:
            with web._principal(active) as conn:
                if not _installed(conn): raise HTTPException(503,'Penyimpanan belum siap.')
                known = read.receipt(conn,values['permintaan'],active[0])
                if not known and not _gate().configured(): raise HTTPException(503,PAUSED)
                attempted=True
                dispatch.delete_invoice(conn,ident,values['revisi'],values['permintaan'],values['alasan'],values['fingerprint'])
            return RedirectResponse(BASE+'/'+str(ident),status_code=303)
    except Exception as exc:
        if isinstance(exc,HTTPException) and exc.status_code not in (409,422,503):raise
        code,error=_problem(exc); uncertain=attempted and code==503 and not isinstance(exc,(psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction))
        if not uncertain:values['fingerprint']=''
        return _delete_page(request,active,ident,values,error=error['message'],code=code,uncertain=uncertain)
    return _delete_page(request,active,ident,values,snapshot)


@router.get(BASE+'/{ident}')
def detail(request: Request, ident: UUID, versi: str='', history_page: int=1, versions_page: int=1, journals_page: int=1):
    active = _session(request)
    if not _present(active): return legacy.detail(request,ident)
    revision = dispatch.revision(versi) if versi else None
    def load():
        with preview_tx.connection(active) as conn:
            if not _installed(conn): raise HTTPException(503,'Detail belum siap.')
            record = _actions(conn,_load_record(conn,ident,revision))
            for name,number,reader in (('history',history_page,lambda:read.history(conn,record,history_page)),('versions',versions_page,lambda:read.versions(conn,ident,versions_page)),('journals',journals_page,lambda:read.journals(conn,ident,journals_page))):
                rows=reader();record[name]=rows[:paging.size()]
                record[name+'_paging_html']=paging.controls(BASE+'/'+str(ident),number,len(rows)>paging.size(),count=len(rows),page_key=name+'_page',label={'history':'Riwayat per halaman','versions':'Versi per halaman','journals':'Jurnal per halaman'}[name])
        return detail_view.detail(record)
    return web._stream_page('Detail Faktur Barang',active,request,load,'<section class="panel" aria-busy="true"><h2>Faktur Barang</h2><p>Memuat rincian, saldo dan jejak perubahan…</p></section>',fixed=_header())

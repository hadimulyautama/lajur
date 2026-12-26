"""Ruang kerja kas dan bank; posting tetap melalui detail draf jurnal."""
from .list_paging import size as list_size,offset as list_offset,page as list_page,controls as list_controls,window as list_window,history_controls
from .tampilan_tanggal import tanggal_tampil
from html import escape
import os
from urllib.parse import quote, urlencode
from uuid import UUID, uuid4

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from . import biaya_nav, biaya_terutang, dokumen_biaya_gate, kas_bank, web, daftar_transaksi_mobile as mobile
from .jurnal import JurnalTidakValid

router = APIRouter()


def _session(request):
    if not web._posting_enabled():
        raise HTTPException(404, 'Tidak tersedia.')
    return web._session(request)


def _tabel(judul, kolom, body):
    headers = ''.join('<th scope="col">' + nama + '</th>' for nama in kolom)
    return (f'<section class="panel"><h2>{judul}</h2><div class="table-wrap"><table>'
            f'<thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div></section>')


def _kosong(n, teks):
    return f'<tr><td class="empty" colspan="{n}">{teks}</td></tr>'


def _rekening(kode, nama, aktif, *, reconciliation=False):
    label = escape(nama) + ('' if aktif else ' (nonaktif)')
    extra=''
    if reconciliation:
        label='<a href="/kas-bank/'+quote(kode,safe='')+'/rekonsiliasi" aria-label="Rekonsiliasi rekening '+escape(nama,quote=True)+'">'+label+'</a>'
    if os.environ.get('LAJUR_BUKU_BESAR_ENABLED') == '1':
        query = urlencode(dict(akun=kode, mode='expanded', kosong='1'))
        ledger='<a href="/buku-besar?'+escape(query,quote=True)+'">'+('Buku Besar'if reconciliation else label)+'</a>'
        if reconciliation:extra=' · '+ledger
        else:label=ledger
    return (label + '<br><small><a href="/akun/' + quote(kode, safe='')
            + '/ubah">Atur akun</a>'+extra+'</small>')


def _ringkasan(saldo=None, mutasi=None, *, reconciliation=False, statuses=None):
    balances=movements=''
    if saldo is not None:
        balances=''.join(mobile.record_row([escape(kode),_rekening(kode,nama,aktif,reconciliation=reconciliation),kas_bank.rupiah(nilai)],
            labels=('Kode','Rekening','Saldo buku'),row_key='cash-account:'+kode)for kode,nama,aktif,nilai in saldo[:list_size()])or _kosong(3,'Belum ada rekening pada kelompok Kas dan Bank (1100).')
        def status(ident,ordinal,kode):
            if not reconciliation:return 'Belum diverifikasi'
            from .rekonsiliasi_bank import STATUSES
            label=STATUSES.get((statuses or{}).get((ident,ordinal)),'Belum diverifikasi')
            return '<a href="/kas-bank/'+quote(kode,safe='')+'/rekonsiliasi?sisi=jurnal">'+escape(label)+'</a>'
        movements=''.join(mobile.record_row([tanggal_tampil(tanggal),'<a href="/jurnal/'+str(ident)+'">'+escape(teks)+'</a>',escape(kode),kas_bank.rupiah(debit),kas_bank.rupiah(kredit),status(ident,ordinal,kode)],
            labels=('Tanggal','Jurnal','Kode akun','Masuk','Keluar','Rekonsiliasi'),row_key='cash-movement:'+str(ident)+':'+str(ordinal))for ident,tanggal,teks,kode,debit,kredit,ordinal in mutasi[:list_size()])or _kosong(6,'Belum ada mutasi yang diposting.')
    else:
        balances=_kosong(3,'Memuat saldo kas dan bank…');movements=_kosong(6,'Memuat mutasi kas dan bank…')
    accounts=_tabel('Saldo kas dan bank',('Kode','Rekening','Saldo buku'),balances).replace('<table>','<table data-record-list data-list-primary>',1)
    entries=_tabel('Mutasi kas dan bank',('Tanggal','Jurnal','Kode akun','Masuk','Keluar','Rekonsiliasi'),movements).replace('<table>','<table data-record-list data-list-primary>',1)
    return(mobile.STYLE+'<p class="subtitle">Saldo buku mengikuti susunan kelompok akun 1100 saat ini. Mutasi berasal dari jurnal yang sudah diposting. Rincian Buku Besar dibuka dengan filter akun dan periode laporan yang dapat dipilih.</p>'
        +('<p role="note">Buka rekening untuk mencocokkan bukti rekening koran dengan mutasi buku. Pencocokan tidak membentuk jurnal; kas fisik tetap diperiksa terpisah. Status posting tidak membuktikan rekonsiliasi.</p>'if reconciliation else'<p role="note">Rekonsiliasi belum diverifikasi: belum ada bukti pasangan rekening koran atau pemeriksaan kas fisik pada halaman ini. Status posting tidak membuktikan rekonsiliasi.</p>')
        +('<p><a class="action secondary" href="/pembelian/penyelesaian/uangsupplier">Pembayaran pemasok</a></p>'if os.environ.get('LAJUR_SUPPLIER_MONEY71_ENABLED')=='1'else'')
        +accounts+(history_controls(saldo,'saldo_page','Rekening per halaman')if saldo is not None else list_controls('/kas-bank',list_page('saldo_page'),False,label='Rekening per halaman',page_key='saldo_page',loading=True))+entries
        +(list_controls('/kas-bank',list_page(),len(mutasi)>list_size(),count=len(mutasi),label='Mutasi per halaman')if mutasi is not None else list_controls('/kas-bank',list_page(),False,label='Mutasi per halaman',loading=True))+mobile.SCRIPT)


@router.get('/kas-bank')
@router.get('/kas-bank/mutasi')
@router.get('/kas-bank/pembayaran-pemasok')
def kas_bank_page(request: Request):
    session = _session(request)
    from . import cash_bank_web as lists
    tab=next(key for key,page in lists.PAGES.items()if page[1]==request.url.path)
    if not lists.available(tab):raise HTTPException(404, 'Tidak tersedia.')
    response=lists.shell(request,session,tab)
    if response is not None:return response
    if tab!='rekening':return RedirectResponse('/kas-bank?native=1',status_code=303)

    def load():
        with web._principal(session, read_snapshot=True) as connection:
            saldo = connection.execute(kas_bank.SALDO+' LIMIT '+str(list_size()+1)+' OFFSET '+str(list_offset(list_page('saldo_page')))).fetchall()
            from . import dokumen_biaya_hapus_gate as removal
            query=kas_bank.MUTASI
            if removal.installed(connection):
                if not removal.ready(connection):raise RuntimeError('Metadata Hapus biaya tidak lengkap.')
                query=query.replace('ORDER BY j.tanggal','WHERE NOT EXISTS(SELECT FROM lajur.jurnal_biaya_dihapus h WHERE (h.perusahaan_id,h.jurnal_id)=(j.perusahaan_id,j.id)) ORDER BY j.tanggal')
            mutasi = connection.execute(query.replace('LIMIT 100','LIMIT '+str(list_size()+1)+' OFFSET '+str(list_offset(list_page())))).fetchall()
            from . import rekonsiliasi_bank_gate as matching,rekonsiliasi_bank as evidence
            reconciliation=matching.installed(connection)
            statuses={}
            if reconciliation:
                if not matching.ready(connection):raise RuntimeError('Reader Rekonsiliasi Bank belum siap.')
                statuses=evidence.movement_statuses(connection,[(row[0],row[6])for row in mutasi[:list_size()]])
        return _ringkasan(saldo, mutasi,reconciliation=reconciliation,statuses=statuses)

    return web._stream_page('Kas & Bank', session, request, load, _ringkasan())


def _form(session, csrf, key, pilihan=None, values=None, error=''):
    values = values or {}
    loading = ' disabled' if pilihan is None else ''
    def akun(field, label, kategori):
        rows = [(k, n) for k, n, c in (pilihan or ()) if c == kategori]
        options = ['<option value="">Pilih akun</option>']
        for kode, nama in rows:
            selected = ' selected' if values.get(field) == kode else ''
            options.append(f'<option value="{escape(kode, quote=True)}"{selected}>{escape(kode)} — {escape(nama)}</option>')
        return (f'<label>{label}<select name="{field}" required' + ('' if rows else ' disabled')
                + '>' + ''.join(options) + '</select></label>')
    siap = pilihan is not None and {c for _, _, c in pilihan} == {'aset', 'beban'}
    disabled = '' if siap else ' disabled'
    note = '<p role="alert">' + escape(error) + '</p>' if error else ''
    if pilihan is not None and not siap:
        note += '<p>Siapkan akun beban dan subakun aktif kelompok Kas dan Bank melalui menu Daftar Akun.</p>'
    return ('<section class="panel"><p>Pilih rekening yang membayar dan akun beban. '
            'Saldo berubah setelah draf diperiksa dan diposting.</p>' + note
            + '<form method="post" action="/biaya/baru">' + web._hidden(csrf) + web._company_hidden(session)
            + f'<input type="hidden" name="key" value="{key}"><div class="form-grid">'
            + akun('sumber', 'Dibayar dari', 'aset') + akun('beban', 'Akun beban', 'beban')
            + '<label>Jumlah (Rp)<input name="jumlah" inputmode="decimal" required value="'
            + escape(values.get('jumlah', ''), quote=True) + '"' + loading + '></label>'
            + '<label>Keterangan<input name="keterangan" maxlength="480" required value="'
            + escape(values.get('keterangan', ''), quote=True) + '"' + loading + '></label></div>'
            + f'<p><button{disabled}>Simpan draf biaya</button> <a href="/biaya">Batal</a></p></form></section>')


@router.get(biaya_nav.HOME)
def biaya_home(request: Request, q: str = '', page: int = 1):
    session = _session(request)
    if dokumen_biaya_gate.enabled():
        from .dokumen_biaya_draf_web import daftar_dokumen
        return daftar_dokumen(request,session,q,page)
    if biaya_terutang.enabled():
        from .biaya_terutang_web import _daftar
        return _daftar(request, q, page, path=biaya_nav.HOME, session=session)
    return web._page('Biaya', '<p class="subtitle">Catat pengeluaran perusahaan.</p>'
                     f'<p><a class="action" href="{biaya_nav.NEW}">Tambah biaya</a></p>'
                     '<p>Untuk melihat saldo dan mutasi rekening, gunakan menu Kas &amp; Bank.</p>',
                     session)


@router.get(biaya_nav.NEW)
@router.get('/kas-bank/biaya')
def biaya_form(request: Request):
    session = _session(request)
    if request.url.path == biaya_nav.NEW and dokumen_biaya_gate.enabled():
        return RedirectResponse('/biaya/dokumen/baru',status_code=303)
    key, csrf = uuid4(), request.cookies.get('lajur_csrf', '')
    def load():
        with web._principal(session) as connection:
            pilihan = connection.execute(kas_bank.PILIHAN).fetchall()
        return _form(session, csrf, key, pilihan)
    return web._stream_page('Tambah biaya', session, request, load, _form(session, csrf, key),
                            fixed=biaya_nav.choice('sekarang', biaya_terutang.enabled()))


@router.post(biaya_nav.NEW)
@router.post('/kas-bank/biaya')
def biaya_simpan(request: Request, company: UUID = Form(...), csrf: str = Form(...),
                 key: UUID = Form(...), sumber: str = Form(...), beban: str = Form(...),
                 jumlah: str = Form(...), keterangan: str = Form(...)):
    session = _session(request)
    web._csrf(request, session, csrf)
    web._check_company(session, company)
    try:
        with web._principal(session) as connection:
            ident = kas_bank.simpan_draf(connection, session, key, sumber, beban, jumlah, keterangan)
    except JurnalTidakValid as exc:
        with web._principal(session) as connection:
            pilihan = connection.execute(kas_bank.PILIHAN).fetchall()
        values = dict(sumber=sumber, beban=beban, jumlah=jumlah, keterangan=keterangan)
        response = web._page('Tambah biaya', biaya_nav.choice('sekarang', biaya_terutang.enabled())
                             + _form(session, csrf, key, pilihan, values, str(exc)), session)
        response.status_code = 422
        return response
    return RedirectResponse(f'/draf/{ident}', status_code=303)

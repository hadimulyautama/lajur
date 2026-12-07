"""Draf, pengakuan beban, pelunasan dan laporan utang per perusahaan aktif."""
from . import daftar_transaksi_mobile as mobile
from .list_paging import size as list_size,offset as list_offset,page as list_page,history_sql,history_controls,window as list_window
from .list_paging import sql as list_sql,controls as list_controls
from .tampilan_tanggal import tanggal_tampil
from urllib.parse import parse_qsl
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from . import biaya_terutang as utang, biaya_nav, web
from .produk_web import field, navigate, select, table, text

BASE = '/biaya-terutang'
DRAFT_FIELDS = ('pemasok_id', 'tanggal', 'jatuh_tempo', 'akun_beban', 'jumlah', 'keterangan')
ACTIONS = {
    'baru': {'id', 'revisi', *DRAFT_FIELDS},
    'ubah': {'revisi', *DRAFT_FIELDS},
    'posting': {'revisi'},
    'bayar': {'tanggal', 'akun_kas', 'jumlah'},
    'koreksi': {'tanggal', 'alasan'},
}
LIST_HEADERS = ('Dokumen', 'Pemasok', 'Tanggal', 'Jatuh tempo', 'Nilai', 'Sisa utang', 'Status')
STYLES = """<style>
.ap{min-width:0}.ap .actions{display:flex;align-items:center;flex-wrap:wrap;gap:16px;margin:12px 0 20px}
.ap .actions a:not(.action){display:inline-flex;align-items:center;min-height:44px}
.ap .table-wrap{max-width:100%}.ap .table-wrap:focus-visible{outline:3px solid #28754e;outline-offset:2px}
.ap table{overflow-wrap:normal;word-break:normal}
.ap .ap-documents table{min-width:968px}
.ap .ap-documents th{white-space:nowrap}
.ap .ap-documents :is(th,td):first-child{min-width:180px;max-width:360px}
.ap .ap-documents :is(th,td):nth-child(2){min-width:140px;max-width:280px}
.ap .ap-documents td:nth-child(-n+2){overflow-wrap:anywhere}
.ap .ap-documents :is(th,td):nth-child(3),.ap .ap-documents :is(th,td):nth-child(4){min-width:112px;white-space:nowrap}
.ap .ap-documents .amount{min-width:140px}
.ap .ap-documents :is(th,td):last-child{min-width:144px;white-space:nowrap}
.ap .ap-documents td[colspan]{max-width:none;white-space:normal}
.ap .ap-summary td:first-child{min-width:144px;overflow-wrap:anywhere}
.ap caption{text-align:left;font-size:17px;font-weight:700;color:#213d31;padding-bottom:12px}
.ap .amount{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
.ap .status{display:inline-block;border-radius:6px;padding:3px 8px;background:#e9f1ed;color:#284b3a}
.ap .alert{border-left:4px solid #995500;background:#fff5e9;color:#583914;padding:12px 16px}
.ap .hint,.ap small{color:#435c4f}.ap dt,.ap small{font-size:13px}
.ap .facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:14px;margin:0}
.ap .ap-overview .facts{grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))}
.ap .ap-overview dd{white-space:nowrap;overflow-wrap:normal;font-variant-numeric:tabular-nums}
.ap dd{margin:3px 0 0;font-weight:650;overflow-wrap:anywhere}.ap fieldset{border:0;margin:0;padding:0;min-width:0}
.ap input:not([type=hidden]),.ap select{font-size:16px}.ap .panel{overflow-wrap:anywhere}
.ap details>summary{cursor:pointer;font-weight:700;color:#25573f;padding:12px 0}
.ap summary:focus-visible{outline:3px solid #28754e;outline-offset:2px}.ap .secondary{background:#edf3ef;color:#28533f}
@media(max-width:600px){.ap form button{width:100%}.ap .facts{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>"""


def require_enabled():
    if not utang.enabled():
        raise HTTPException(404, 'Tidak tersedia.')


router = APIRouter(dependencies=[Depends(require_enabled)])


async def browser_form(request: Request):
    if request.headers.get('content-type', '').partition(';')[0].strip().lower() != 'application/x-www-form-urlencoded':
        raise HTTPException(415, 'Format formulir tidak didukung.')
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 8192:
            raise HTTPException(413, 'Formulir terlalu besar.')
        body.extend(chunk)
    try:
        pairs = parse_qsl(body.decode('ascii'), keep_blank_values=True, strict_parsing=True,
                          errors='strict', max_num_fields=14)
    except (ValueError, UnicodeError):
        raise HTTPException(422, 'Formulir tidak valid.') from None
    action = request.url.path.rsplit('/', 1)[-1]
    data = dict(pairs)
    if len(pairs) != len(data) or set(data) - (ACTIONS[action] | {'csrf', 'company', 'request_key'}):
        raise HTTPException(422, 'Kolom formulir tidak valid.')
    if any('\x00' in item for item in data.values()):
        raise HTTPException(422, 'Isi formulir tidak valid.')
    return data


def as_uuid(value):
    try:
        return UUID(value)
    except (TypeError, ValueError, AttributeError):
        raise HTTPException(422, 'Identitas formulir tidak valid.') from None


def authorize(request, data):
    session = web._session(request)
    token = data.get('csrf', '')
    if not token.isascii():
        raise HTTPException(403, 'Permintaan tidak sah.')
    web._csrf(request, session, token)
    web._check_company(session, as_uuid(data.get('company')))
    return session


def rev(data):
    raw = data.get('revisi', '')
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 10 or int(raw) >= 2147483647:
        raise HTTPException(422, 'Revisi dokumen tidak valid.')
    return int(raw)


def hidden(name, value):
    return f'<input type="hidden" name="{name}" value="{text(value)}">'


def form_head(path, session, csrf, key):
    return (f'<form method="post" action="{text(path)}">' + web._hidden(csrf)
            + web._company_hidden(session) + hidden('request_key', key))


def empty_row(columns, message):
    return f'<tr><td class="empty" colspan="{columns}">{text(message)}</td></tr>'


def cash(minor):
    return utang.rupiah(minor) if minor is not None else '—'


def money_cell(minor):
    return '<td class="amount">' + cash(minor) + '</td>'


def facts(items):
    return '<dl class="facts">' + ''.join(
        f'<div><dt>{text(label)}</dt><dd>{text(value)}</dd></div>' for label, value in items
    ) + '</dl>'


def wrap(content):
    return '<div class="ap">' + content + '</div>'


def fixed(back=False):
    return STYLES


def listing(rows, q, page, path=BASE):
    entries=[];previous=None
    for row in (rows or [])[:list_size()]:
        day=row['tanggal'];month=mobile.month(day)[0]
        if month!=previous:entries.append(mobile.heading(day,7));previous=month
        status=utang.STATUS[row['status']]
        cells=['<a href="'+BASE+'/'+text(row['id'])+'">'+text(row['keterangan'])+'</a>',text(row['nama_pemasok']),text(tanggal_tampil(day)),
            text(tanggal_tampil(row['jatuh_tempo'])),(cash(row['jumlah']),{'class':'amount'}),(cash(row['sisa']),{'class':'amount'}),'<span class="status">'+text(status)+'</span>']
        entries.append(mobile.row(cells,day=day,url=BASE+'/'+str(row['id']),number=row['keterangan'],party=row['nama_pemasok'],amount=cash(row['jumlah']),status=status,
            status_kind='success'if row['status']=='lunas'else'danger'if row['status']=='dibalik'else'warning'if row['status']in('sebagian','terbuka')else'neutral',
            marker='Jatuh tempo '+tanggal_tampil(row['jatuh_tempo']),balance='Sisa utang '+cash(row['sisa'])))
    if rows is None:entries.append('<tr data-list-decoration="state"><td colspan="7" role="status">Memuat biaya terutang…</td></tr>')
    elif rows==[]:entries.append(empty_row(7,'Tidak ada dokumen yang cocok.'if q or page>1 else'Belum ada biaya terutang.').replace('<tr>','<tr data-list-decoration="state">',1))
    rendered=table('Daftar biaya terutang',LIST_HEADERS,''.join(entries)).replace('<table>','<table data-transaction-list data-list-primary>',1)
    return mobile.STYLE+wrap('<section class="panel ap-documents">'+rendered+navigate(path,page,bool(rows and len(rows)>list_size()),{'q':q})+'</section>')+mobile.SCRIPT


def check_page(page):
    if not 1 <= page <= 100000:
        raise HTTPException(422, 'Halaman tidak valid.')


@router.get(BASE)
def daftar(request: Request, q: str = '', page: int = 1):
    return _daftar(request, q, page, path=BASE, session=web._session(request))


def _daftar(request, q, page, *, path, session):
    check_page(page)
    if len(q) > 100 or '\x00' in q:
        raise HTTPException(422, 'Kata pencarian terlalu panjang.')
    controls = ('<p class="subtitle">Catat biaya yang dibayar sekarang atau nanti. '
                'Pembayaran yang sudah diposting terlihat di Kas &amp; Bank.</p>'
                f'<div class="actions"><a class="action" href="{biaya_nav.NEW}">Tambah biaya</a>'
                f'<a href="{BASE}/laporan">Laporan utang pemasok</a></div>'
                f'<section class="panel"><form method="get" action="{path}">'
                + field('q', 'Cari pemasok atau keterangan', {'q': q}, 'type="search" maxlength="100"')
                + '<button>Cari biaya</button></form></section>')

    def load():
        with web._principal(session, read_snapshot=True) as conn:
            rows = utang.daftar(conn, q, page)
        return listing(rows, q, page, path)

    return web._stream_page('Biaya', session, request, load, listing(None, q, page, path),
                            fixed=fixed() + wrap(controls))


def select_choice(choices, group, name, label, values):
    selected = str(values.get(name) or '')
    items = [(str(code), caption) for code, caption in (choices or {}).get(group, [])]
    if selected and selected not in dict(items):
        items.append((selected, 'Pilihan sebelumnya · periksa kembali'))
    return select(name, label, [('', 'Pilih ' + label.lower()), *items], selected, 'required')


def editor(session, csrf, ident, key, revision, values, choices=None, *, new=False):
    disabled = ' disabled' if choices is None else ''
    path = BASE + ('/baru' if new else f'/{ident}/ubah')
    dates = field('tanggal', 'Tanggal biaya', values, 'type="date" required') + field(
        'jatuh_tempo', 'Jatuh tempo', values, 'type="date" required')
    fields = (select_choice(choices, 'pemasok', 'pemasok_id', 'Pemasok', values) + dates
              + select_choice(choices, 'beban', 'akun_beban', 'Akun beban', values)
              + field('jumlah', 'Jumlah biaya (Rp)', values, 'inputmode="decimal" maxlength="16" required')
              + field('keterangan', 'Keterangan atau referensi', values, 'maxlength="420" required'))
    no_choices = choices is not None and (not choices['pemasok'] or not choices['beban'])
    tip = ('<p class="hint">Tambahkan pemasok aktif melalui menu Kontak atau akun beban aktif '
           'melalui menu Daftar Akun untuk menyimpan draf.</p>') if no_choices else ''
    return wrap('<section class="panel">' + form_head(path, session, csrf, key)
                + (hidden('id', ident) if new else '') + hidden('revisi', revision)
                + f'<fieldset{disabled}><legend>Rincian biaya</legend><div class="form-grid">{fields}</div>'
                '<p class="hint">Isi rupiah tanpa pemisah ribuan. Draf belum mencatat utang. Saat diposting, akun utang mengikuti pemetaan pemasok.</p>'
                + tip + '<button type="submit"' + (' disabled' if disabled or no_choices else '') + '>Simpan draf</button>'
                '</fieldset><a href="'+(BASE+'/'+str(ident) if revision else biaya_nav.HOME)+'">Batal</a></form></section>')


def date_defaults():
    today = utang.hari_ini().isoformat()
    return {'tanggal': today, 'jatuh_tempo': today}


def form_values(row):
    values = {k: str(row[k]) for k in DRAFT_FIELDS}
    whole, cents = divmod(int(row['jumlah']), 100)
    values['jumlah'] = f'{whole}.{cents:02d}'
    return values


def editor_page(request, ident, *, new, q):
    if len(q) > 100 or '\x00' in q:
        raise HTTPException(422, 'Pencarian pemasok terlalu panjang.')
    session = web._session(request)
    csrf, key = request.cookies.get('lajur_csrf', ''), uuid4()
    values = date_defaults() if new else {}
    path = BASE + ('/baru' if new else f'/{ident}/ubah')
    search = (f'<details class="panel"><summary>Cari pemasok lainnya</summary><form method="get" action="{path}">'
              + field('q', 'Nama pemasok', {'q': q}, 'type="search" maxlength="100"')
              + '<p class="hint">Cari pemasok sebelum mengisi rincian biaya.</p><button>Cari pemasok</button></form></details>')

    def load():
        with web._principal(session, read_snapshot=True) as conn:
            record = None if new else utang.detail(conn, ident)
            if not new and (not record or record['status'] != 'draf'):
                return wrap('<section class="panel">Draf tidak tersedia untuk diubah.</section>')
            choices = utang.pilihan(conn, q, None if new else record['pemasok_id'])
        return editor(session, csrf, ident, key, 0 if new else record['revisi'], values if new else form_values(record),
                      choices, new=new)

    shell = editor(session, csrf, ident, key, 0, values, new=new)
    heading = biaya_nav.choice('nanti', True) if new else fixed(True)
    return web._stream_page('Tambah biaya' if new else 'Draf biaya terutang', session, request,
                            load, shell, fixed=(fixed() + heading if new else heading) + wrap(search))


@router.get(BASE + '/baru')
def baru(request: Request, q: str = ''):
    return editor_page(request, uuid4(), new=True, q=q)


@router.get(BASE + '/{ident}/ubah')
def ubah_form(request: Request, ident: UUID, q: str = ''):
    return editor_page(request, ident, new=False, q=q)


def operation_form(kind, session, csrf, ident, key, values, *, revision=None, choices=None, loading=False):
    disabled = ' disabled' if loading else ''
    form = form_head(f'{BASE}/{ident}/{kind}', session, csrf, key)
    if kind == 'posting':
        controls = (hidden('revisi', revision)
                    + '<p>Posting mencatat debit ke akun beban dan kredit ke akun utang pemasok.</p>')
        label = 'Posting biaya'
    elif kind == 'bayar':
        controls = ('<div class="form-grid">' + field('tanggal', 'Tanggal pembayaran', values, 'type="date" required')
                    + select_choice(choices, 'kas', 'akun_kas', 'Akun kas atau bank', values)
                    + field('jumlah', 'Jumlah pembayaran (Rp)', values, 'inputmode="decimal" maxlength="16" required') + '</div>')
        if not loading and not (choices or {}).get('kas'):
            controls += '<p class="hint">Tambahkan akun kas atau bank aktif untuk mencatat pembayaran.</p>'
            disabled = ' disabled'
        label = 'Catat pembayaran'
    else:
        controls = ('<p>Jurnal pembalik menutup sisa utang dan membalik beban. Tidak ada pergerakan kas.</p>'
                    '<div class="form-grid">' + field('tanggal', 'Tanggal pembalikan', values, 'type="date" required')
                    + field('alasan', 'Alasan pembalikan', values, 'maxlength="420" required') + '</div>')
        label = 'Balik jurnal biaya'
    return (form + f'<fieldset{disabled}>' + controls + f'<button type="submit"{disabled}>'
            + label + '</button></fieldset></form>')


def detail_content(session, csrf, ident, record=None, choices=None):
    row = record or {}
    name = text(row.get('keterangan'))
    status = utang.STATUS[row['status']] if record else 'Memuat status'
    sections = [f'<section class="panel"><h2>{name or "Rincian biaya"}</h2><p class="status">{text(status)}</p>']
    sections.append(facts([('Pemasok', row.get('nama_pemasok')), ('Tanggal biaya', tanggal_tampil(row.get('tanggal'))),
                           ('Jatuh tempo', tanggal_tampil(row.get('jatuh_tempo'))), ('Akun beban', row.get('akun_beban')),
                           ('Akun utang', row.get('akun_utang')), ('Nilai biaya', cash(row.get('jumlah'))),
                           ('Dibayar', cash(row.get('dibayar'))), ('Sisa utang', cash(row.get('sisa')))]))
    if row.get('jurnal_id'):
        sections.append(f'<p><a href="/jurnal/{text(row["jurnal_id"])}">Lihat jurnal biaya</a></p>')
    if row.get('jurnal_balik_id'):
        sections.append(f'<p><a href="/jurnal/{text(row["jurnal_balik_id"])}">Lihat jurnal pembalikan</a>'
                        f' · {text(tanggal_tampil(row["tanggal_balik"]))} · {text(row["alasan_balik"])}</p>')
    sections.append('</section>')
    history = ''.join(f'<tr><td>{text(tanggal_tampil(p["tanggal"]))}</td><td>{text(p["akun_kas"])}</td>' + money_cell(p['jumlah'])
                      + f'<td><a href="/jurnal/{text(p["jurnal_id"])}">Lihat jurnal pembayaran</a></td></tr>'
                      for p in list_window(row.get('pembayaran',()),'bayar_page')[:list_size()])
    if record and not history:
        history = empty_row(4, 'Belum ada pembayaran.')
    sections.append('<section class="panel">' + table('Riwayat pembayaran', ('Tanggal', 'Kas / bank', 'Jumlah', 'Jurnal'),
                                                      history) + history_controls(list_window(row.get('pembayaran',()),'bayar_page'),'bayar_page','Pembayaran per halaman')+'</section>')
    draft = row.get('status') == 'draf'
    if draft or not record:
        edit = f'<p><a href="{BASE}/{ident}/ubah">Ubah draf</a></p>' if draft else ''
        sections.append('<section class="panel"><h2>Pengakuan biaya</h2>' + edit
                        + operation_form('posting', session, csrf, ident, uuid4(), {},
                                         revision=row.get('revisi', 0), loading=not record) + '</section>')
    open_balance = row.get('status') in ('terbuka', 'sebagian')
    if open_balance or not record:
        sections.append('<section class="panel"><h2>Pembayaran</h2>'
                        + operation_form('bayar', session, csrf, ident, uuid4(), date_defaults(),
                                         choices=choices, loading=not record) + '</section>')
    if row.get('status') == 'terbuka' and not row.get('dibayar'):
        sections.append('<details class="panel"><summary>Koreksi jurnal biaya</summary>'
                        + operation_form('koreksi', session, csrf, ident, uuid4(), date_defaults()) + '</details>')
    elif row.get('dibayar'):
        sections.append('<p class="hint">Biaya dengan pembayaran tercatat tidak dapat dibalik melalui formulir ini.</p>')
    return wrap(''.join(sections))


def report_content(result, value, page):
    data = result or {}
    docrows = data.get('dokumen', ())
    doc_labels=('Dokumen','Pemasok','Tanggal biaya','Jatuh tempo','Nilai','Dibayar','Sisa utang','Umur utang')
    docs=''.join(mobile.record_row([f'<a href="{BASE}/{text(d["id"])}">{text(d["keterangan"])}</a>',text(d['nama_pemasok']),
        text(tanggal_tampil(d['tanggal'])),text(tanggal_tampil(d['jatuh_tempo'])),(cash(d['jumlah']),{'class':'amount'}),
        (cash(d['dibayar']),{'class':'amount'}),(cash(d['sisa']),{'class':'amount'}),text(utang.AGE_LABELS[d['kategori']])],
        labels=doc_labels,row_key='legacy-payable:'+str(d['id']))for d in docrows[:list_size()])
    suppliers = ''.join('<tr><td>' + text(r['nama_pemasok']) + '</td>' + money_cell(r['sisa']) + '</tr>'
                        for r in list_window(data.get('pemasok',()),'pemasok_page')[:list_size()])
    controls = ''.join(f'<tr><td>{text(r["akun_utang"])} · {text(r["nama"])}</td>' + money_cell(r['buku_besar'])
                       + money_cell(r['pembantu']) + money_cell(r['selisih']) + '</tr>' for r in list_window(data.get('kontrol',()),'kontrol_page')[:list_size()])
    ages = ''.join(f'<tr><td>{text(label)}</td>{money_cell(data["umur"].get(group, 0))}</tr>'
                   for group, label in utang.AGE_LABELS.items()) if result is not None else ''
    def section(label, cols, rows, message, variant=''):
        rendered=table(label,cols,rows or(empty_row(len(cols),message)if result is not None else''))
        if variant=='ap-documents':rendered=rendered.replace('<table>','<table data-record-list data-list-primary>',1)
        return f'<section class="panel {variant}">'+rendered+'</section>'
    overview = '<section class="panel ap-overview">' + facts([('Tanggal laporan', tanggal_tampil(value)), ('Utang Biaya terutang lama saja', cash(data.get('total_sisa')))]) + '</section>'
    from .persediaan_gate import enabled as inventory_enabled
    scope='<p class="hint">Laporan ini hanya mencakup Biaya terutang lama, belum termasuk Biaya multibaris dan Pembelian Barang.</p>'
    if inventory_enabled():scope+='<p><a href="/pembelian/utang">Buka Utang Pemasok gabungan seluruh sumber</a></p>'
    return mobile.STYLE+wrap(scope+overview + section('Umur utang', ('Kelompok jatuh tempo', 'Sisa utang'), ages, 'Belum ada saldo.', 'ap-summary')
                + section('Saldo per pemasok', ('Pemasok', 'Sisa utang'), suppliers, 'Tidak ada saldo pemasok.', 'ap-summary')+history_controls(list_window(data.get('pemasok',()),'pemasok_page'),'pemasok_page','Pemasok per halaman')
                + section('Saldo per dokumen', ('Dokumen', 'Pemasok', 'Tanggal biaya', 'Jatuh tempo', 'Nilai', 'Dibayar', 'Sisa utang', 'Umur utang'),
                          docs, 'Tidak ada dokumen bersaldo pada halaman ini.', 'ap-documents')
                + navigate(BASE + '/laporan', page, len(docrows) > list_size(), {'per': value})
                + section('Rekonsiliasi akun utang', ('Akun kontrol', 'Buku besar', 'Buku pembantu', 'Selisih'),
                          controls, 'Belum ada akun kontrol.')+history_controls(list_window(data.get('kontrol',()),'kontrol_page'),'kontrol_page','Akun kontrol per halaman')
                + '<p class="hint">Selisih adalah saldo kredit bersih buku besar dikurangi saldo buku pembantu. '
                  'Jurnal manual pada akun kontrol dapat menimbulkan selisih.</p>')+mobile.SCRIPT


@router.get(BASE + '/laporan')
def laporan(request: Request, per: str | None = None, page: int = 1):
    session = web._session(request)
    check_page(page)
    try:
        day = utang.hari_ini() if per is None else utang.tanggal_iso(per)
    except ValueError:
        raise HTTPException(422, 'Tanggal laporan tidak valid.') from None
    value = day.isoformat()
    filters = (f'<section class="panel"><form method="get" action="{BASE}/laporan">'
               + field('per', 'Saldo per tanggal', {'per': value}, 'type="date" required')
               + '<button>Tampilkan laporan</button></form></section>')

    def load():
        with web._principal(session, read_snapshot=True) as conn:
            result = utang.laporan(conn, day, page)
        return report_content(result, value, page)

    return web._stream_page('Utang Biaya terutang lama', session, request, load, report_content(None, value, page),
                            fixed=fixed(True) + wrap(filters))


@router.get(BASE + '/{ident}')
def detail(request: Request, ident: UUID):
    session = web._session(request)
    csrf = request.cookies.get('lajur_csrf', '')

    def load():
        with web._principal(session, read_snapshot=True) as conn:
            row = utang.detail(conn, ident)
            if not row:
                return wrap('<section class="panel">Dokumen tidak tersedia di perusahaan ini.</section>')
            choices = utang.pilihan(conn) if row['status'] in ('terbuka', 'sebagian') else {}
        return detail_content(session, csrf, ident, row, choices)

    return web._stream_page('Detail biaya terutang', session, request, load, detail_content(session, csrf, ident),
                            fixed=fixed(True))


def error_message(error):
    if isinstance(error, utang.IsianTidakValid):
        return 422, str(error)
    if error.sqlstate == 'P0002':
        raise HTTPException(404, 'Dokumen atau pilihan tidak tersedia di perusahaan ini.') from None
    if error.sqlstate == '42501':
        raise HTTPException(403, 'Akses tidak tersedia.') from None
    if error.sqlstate == '22023':
        return 422, 'Periksa pemasok, akun, tanggal, dan nilai yang diisi.'
    known_conflicts = {
        'Kunci permintaan sudah digunakan untuk tindakan lain': 'Formulir telah digunakan untuk perubahan lain. Buka kembali dokumen.',
        'Pembayaran melebihi sisa utang': 'Jumlah pembayaran melebihi sisa utang. Periksa saldo terbaru.',
        'Pembalikan hanya untuk dokumen terposting yang belum pernah dibayar atau dibalik':
            'Koreksi hanya tersedia untuk biaya terposting yang belum pernah dibayar atau dibalik.',
        'Dokumen telah berubah atau sudah diposting': 'Draf telah berubah atau sudah diposting. Buka status dokumen terbaru.',
    }
    if error.sqlstate == 'P0003' and error.diag.message_primary in known_conflicts:
        return 409, known_conflicts[error.diag.message_primary]
    if error.sqlstate in ('P0001', 'P0003', '23505', '40001', '40P01'):
        return 409, 'Perubahan belum disimpan. Periksa status dokumen, sisa utang, dan periode pembukuan.'
    raise error


def submit(action, request, ident, data):
    session = authorize(request, data)
    key = as_uuid(data.get('request_key'))
    revision = rev(data) if action in ('baru', 'ubah', 'posting') else None
    if (action == 'baru' and revision != 0) or (action in ('ubah', 'posting') and revision < 1):
        raise HTTPException(422, 'Revisi dokumen tidak valid.')
    try:
        with web._principal(session) as conn:
            if action in ('baru', 'ubah'):
                utang.simpan(conn, ident, revision, key, data)
            elif action == 'posting':
                utang.posting(conn, ident, revision, key)
            elif action == 'bayar':
                utang.bayar(conn, ident, key, data)
            else:
                utang.balik(conn, ident, key, data)
    except (utang.IsianTidakValid, psycopg.Error) as exc:
        status, message = error_message(exc)
        choices = {}
        if action in ('baru', 'ubah', 'bayar'):
            try:
                selected = UUID(data.get('pemasok_id', ''))
            except ValueError:
                selected = None
            with web._principal(session, read_snapshot=True) as conn:
                choices = utang.pilihan(conn, pemasok_id=selected)
        csrf = data['csrf']
        if action in ('baru', 'ubah'):
            content = editor(session, csrf, ident, key, revision, data, choices, new=action == 'baru')
        else:
            content = wrap('<section class="panel">' + operation_form(action, session, csrf, ident, key, data,
                                                                      revision=revision, choices=choices) + '</section>')
        alert = f'<p class="alert" role="alert" tabindex="-1" autofocus>{text(message)}</p>'
        link = '' if action == 'baru' else f'<p><a href="{BASE}/{ident}">Lihat status dokumen terbaru</a></p>'
        navigation = fixed() + biaya_nav.choice('nanti', True) if action == 'baru' else fixed(True)
        response = web._page('Periksa biaya terutang', navigation + wrap(alert + link) + content, session)
        response.status_code = status
        return response
    return RedirectResponse(f'{BASE}/{ident}', status_code=303)


@router.post(BASE + '/baru')
def simpan_baru(request: Request, data=Depends(browser_form)):
    return submit('baru', request, as_uuid(data.get('id')), data)


@router.post(BASE + '/{ident}/ubah')
def simpan_ubah(request: Request, ident: UUID, data=Depends(browser_form)):
    return submit('ubah', request, ident, data)


@router.post(BASE + '/{ident}/posting')
def posting(request: Request, ident: UUID, data=Depends(browser_form)):
    return submit('posting', request, ident, data)


@router.post(BASE + '/{ident}/bayar')
def bayar(request: Request, ident: UUID, data=Depends(browser_form)):
    return submit('bayar', request, ident, data)


@router.post(BASE + '/{ident}/koreksi')
def koreksi(request: Request, ident: UUID, data=Depends(browser_form)):
    return submit('koreksi', request, ident, data)

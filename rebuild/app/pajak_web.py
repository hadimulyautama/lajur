"""Katalog PPN bertanggal. Penulisan hanya lewat principal perusahaan aktif."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from .tampilan_tanggal import tanggal_tampil
from urllib.parse import parse_qsl
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.datastructures import FormData

from . import pajak, web, pajak_tampilan as view
from . import pajak_pasangan as pair, pajak_pasangan_tampilan as pair_view
from . import daftar_transaksi_mobile as mobile
from .produk_web import master_table
from .produk_web import field, navigate, select, table, text, _browser_form


def require_enabled():
    if not pajak.enabled():
        raise HTTPException(404, 'Tidak tersedia.')


router = APIRouter(dependencies=[Depends(require_enabled)])
PAGE_SIZE = 40
STATUS = (('aktif', 'Aktif'), ('arsip', 'Diarsipkan'), ('semua', 'Semua status'))
FIELDS = pajak.KOLOM
STYLES = view.STYLE + """<style>
.ppn{min-width:0}.ppn .action-row{display:flex;align-items:center;flex-wrap:wrap;gap:16px;margin:16px 0}
.ppn fieldset{border:0;margin:0;padding:0;min-width:0}.ppn legend{font-size:17px;font-weight:700;color:#213d31;padding:0}
.ppn input:not([type=hidden]),.ppn select{font-size:16px;max-width:100%}
.ppn .hint,.ppn small{color:#435c4f}.ppn small{display:block}.ppn .hint{font-size:14px;margin:4px 0 12px}
.ppn .alert{border-left:4px solid #995500;background:#fff5e9;padding:12px 16px;color:#583914}
.ppn .subtle{background:#edf3ee;color:#24513e}.ppn .badge-status{background:#edf4ef;color:#264c38;padding:3px 8px;border-radius:6px;white-space:nowrap}
.ppn .table-wrap{max-width:100%}.ppn caption{text-align:left;font-size:17px;font-weight:700;color:#213d31;padding:0 0 12px}
.ppn .table-wrap:focus-visible,.ppn summary:focus-visible{outline:3px solid #28754e;outline-offset:2px}
.ppn summary{cursor:pointer;min-height:44px;padding:10px 0;color:#245b44}
.ppn .wrap{overflow-wrap:anywhere}.ppn details p{margin:6px 0}.ppn .row-details{min-width:12rem}
.ppn .confirm{display:flex;align-items:flex-start;gap:10px;min-height:44px;margin:12px 0}
.ppn .confirm input[type=checkbox]{flex:none;width:20px;height:20px;min-height:20px;margin:1px 0;accent-color:#20583f}
.ppn .page-link{padding:10px 0;margin-right:14px}.ppn .back{display:inline-flex;padding:8px 0}
@media(max-width:600px){.ppn .action-row{align-items:stretch}.ppn form .action-row button{width:100%}}
</style>"""


def session_for(request):
    require_enabled()
    return web._session(request)


async def browser_form(request: Request):
    if request.headers.get('content-type', '').split(';', 1)[0].strip().lower() != 'application/x-www-form-urlencoded':
        raise HTTPException(415, 'Format formulir tidak didukung.')
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 16384:
            raise HTTPException(413, 'Formulir terlalu besar.')
        body.extend(chunk)
    try:
        pairs = parse_qsl(body.decode('ascii'), keep_blank_values=True, strict_parsing=True,
                          errors='strict', max_num_fields=18)
    except (ValueError, UnicodeError):
        raise HTTPException(422, 'Formulir tidak valid.') from None
    allowed = {'csrf', 'company', 'revisi'}
    if request.url.path.endswith('/status'):
        allowed.add('aktif')
    else:
        allowed.update((*FIELDS, 'versi_id', 'gantikan_terbuka'))
    names = [name for name, value in pairs]
    if len(set(names)) != len(names) or set(names) - allowed:
        raise HTTPException(422, 'Kolom formulir tidak valid.')
    return FormData(pairs)


def authorize(request, data):
    session = session_for(request)
    token = data.get('csrf', '')
    if not token.isascii():
        raise HTTPException(403, 'Permintaan tidak sah.')
    web._csrf(request, session, token)
    try:
        company = UUID(data.get('company', ''))
    except ValueError:
        raise HTTPException(422, 'Identitas perusahaan tidak valid.') from None
    web._check_company(session, company)
    return session


def revision_from(data):
    raw = data.get('revisi', '')
    if not raw.isascii() or not raw.isdecimal() or len(raw) > 10 or int(raw) >= 2147483647:
        raise HTTPException(422, 'Revisi aturan tidak valid.')
    return int(raw)


def filters(q, arah, status):
    return (STYLES + '<div class="ppn"><div class="action-row"><a class="action" href="/pajak/baru">Tambah pajak PPN</a></div>'
            '<p class="hint">Siapkan pilihan PPN untuk penjualan atau pembelian. Transaksi memakai versi yang sesuai tanggal dokumen; akun dan bukti tetap diperiksa saat posting.</p>'
            '<section class="panel"><form method="get" action="/pajak"><div class="form-grid">'
            + field('q', 'Cari kode atau nama aturan', {'q': q}, 'type="search" maxlength="100"')
            + select('arah', 'Digunakan untuk', [('', 'Semua transaksi'), *pajak.ARAH.items()], arah)
            + select('status', 'Status katalog', STATUS, status)
            + '</div><div class="action-row"><button type="submit">Terapkan filter</button></div></form></section></div>')


def listing(q, arah, status, page, records=None):
    rows=[]
    for ident,kode,nama,direction,active,mulai,treatment,method,rate,num,den,account,end,account_name in (records or [])[:list_size()]:
        percentage=view.effective(rate,method,num,den)
        available=method in ('umum','nilai_lain') and treatment in ('terutang','nol') and bool(account)
        readiness='Periksa tanggal dan transaksi' if available else 'Periksa dukungan transaksi'
        if method in ('umum','nilai_lain')and treatment in ('terutang','nol')and not account:readiness='Akun PPN belum dipetakan'
        if available and direction=='beli' and method=='nilai_lain':readiness='Belum didukung Biaya / Tagihan Pembelian'
        account_label=(account+' · '+account_name if account_name else account) if account else 'Belum dipetakan'
        cells=[(f'<a href="/pajak/{ident}">{text(nama)}</a><small>{text(kode)}</small>',{'class':'wrap'}),text(view.purpose(direction)),
               '<span class="tax-number">'+text(percentage)+'</span>',text(account_label),
               text(tanggal_tampil(mulai))+'<small>'+text(pajak.PERLAKUAN[treatment])+'</small>',('Aktif'if active else'Diarsipkan')+'<small>'+readiness+'</small>']
        card_note=' · '+readiness if not available or (direction=='beli'and method=='nilai_lain') else ''
        rows.append(mobile.row(cells,day=None,url='/pajak/'+str(ident),number=kode,party=nama,amount=percentage,status='Aktif'if active else'Diarsipkan',status_kind='success'if active else'neutral',marker=view.purpose(direction),balance='Akun '+account_label+' · Versi terbaru mulai '+tanggal_tampil(mulai)+card_note))
    if records==[]:
        msg='Belum ada aturan PPN aktif.'if not q and not arah and status=='aktif'and page==1 else'Tidak ada aturan yang cocok dengan filter.'
        rows.append('<tr><td class="empty" colspan="6">'+msg+'</td></tr>')
    elif records is None:rows.append('<tr><td colspan="6" role="status">Memuat pajak PPN…</td></tr>')
    return ('<div class="ppn"><section class="panel">'+master_table('Daftar pajak PPN',('Nama pajak','Digunakan untuk','Persentase efektif','Akun pajak','Versi terbaru mulai','Status'),''.join(rows))
            +navigate('/pajak',page,bool(records and len(records)>list_size()),dict(q=q,arah=arah,status=status))+'</section></div>')


@router.get('/pajak')
def daftar(request: Request, q: str = '', arah: str = '', status: str = 'aktif', page: int = 1):
    session = session_for(request)
    if len(q) > 100 or arah not in ('', *pajak.ARAH) or status not in dict(STATUS) or not 1 <= page <= 100000:
        raise HTTPException(422, 'Filter katalog tidak valid.')

    def load():
        with web._principal(session, read_snapshot=True) as conn:
            paired = pair.family(conn) if pair.ready(conn) else None
            exclude = "NOT EXISTS(SELECT FROM lajur.pajak_pasangan x WHERE x.perusahaan_id=p.perusahaan_id AND p.id IN(x.beli_id,x.jual_id)) AND " if paired else ""
            records = conn.execute("""SELECT p.id,p.kode,p.nama,p.arah,p.aktif,v.mulai,v.perlakuan,v.metode,v.tarif,v.pembilang,v.penyebut,v.akun,v.sampai,coalesce(r.nama,'')
                FROM lajur.pajak p JOIN LATERAL (
                    SELECT mulai,perlakuan,metode,tarif,pembilang,penyebut,akun,sampai FROM lajur.versi_pajak v
                    WHERE (v.perusahaan_id,v.pajak_id)=(p.perusahaan_id,p.id) ORDER BY mulai DESC LIMIT 1
                ) v ON true
                LEFT JOIN lajur.rekening r ON (r.perusahaan_id,r.kode)=(p.perusahaan_id,v.akun)
                WHERE """ + exclude + """(%s='semua' OR p.aktif=%s) AND (%s='' OR p.arah=%s)
                  AND (strpos(lower(p.kode),lower(%s))>0 OR strpos(lower(p.nama),lower(%s))>0)
                ORDER BY lower(p.nama),p.id LIMIT %s OFFSET %s""",
                (status, status == 'aktif', arah, arah, q, q, list_size() + 1, list_offset(page))).fetchall()
        legacy = listing(q, arah, status, page, records)
        if not paired:return legacy
        active = paired['beli_aktif'] and paired['jual_aktif']
        shown = (status=='semua' or active==(status=='aktif')) and (not q or q.casefold() in (paired['nama']+' '+paired['kode']).casefold())
        return (pair_view.card(paired) if shown else '')+'<details><summary>Aturan lain dan pengaturan lanjutan</summary>'+legacy+'</details>'

    return web._stream_page('Katalog PPN', session, request, load, listing(q, arah, status, page),
                            fixed=filters(q, arah, status), keep_scaffold_on_error=True)


def account_choices(conn, direction=''):
    categories = {'jual': 'liabilitas', 'beli': 'aset'}
    rows = []
    for side, category in categories.items():
        if direction and side != direction:
            continue
        choices = conn.execute("""SELECT r.kode,r.nama FROM lajur.rekening r
            WHERE r.aktif AND r.kategori=%s AND NOT EXISTS (
                SELECT FROM lajur.rekening c WHERE c.perusahaan_id=r.perusahaan_id
                AND c.induk_kode=r.kode AND c.aktif)
            ORDER BY r.kode LIMIT 40""", (category,)).fetchall()
        rows.extend((code, name, category) for code, name in choices)
    return rows


def version_editor(session, csrf, ident, version_id, revision, values, *, accounts=(),
                   open_start=None, loading=False, error=''):
    new = revision == 0
    list_id = 'akun-pajak-memuat' if loading else 'akun-pajak'
    disabled = ' disabled' if loading else ''
    if new:
        identity = (field('kode', 'Kode pajak', values, 'maxlength="40" required')
                    + field('nama', 'Nama pajak', values, 'maxlength="100" required')
                    + select('arah', 'Digunakan untuk', [('', 'Pilih transaksi'), ('jual','Penjualan · PPN Keluaran'),('beli','Pembelian · PPN Masukan')],
                             values.get('arah', ''), 'required'))
    else:
        identity = ''.join(f'<input type="hidden" name="{key}" value="{text(values.get(key))}">'
                           for key in ('kode', 'nama', 'arah'))
    date_fields = (field('mulai', 'Berlaku mulai', values, 'type="date" required')
                   + field('sampai', 'Berlaku sampai (opsional, termasuk tanggal ini)', values, 'type="date"'))
    treatment = select('perlakuan', 'Perlakuan PPN', [('', 'Pilih perlakuan'), *pajak.PERLAKUAN.items()],
                       values.get('perlakuan', ''), 'required')
    method = select('metode', 'Metode DPP', [('', 'Pilih metode'), *pajak.METODE.items()],
                    values.get('metode', ''), 'required')
    account_list = '<datalist id="' + list_id + '">' + ''.join(
        f'<option value="{text(code)}">{text(name)} · {text(category)}</option>' for code, name, category in accounts
    ) + '</datalist>'
    replacement = ''
    if open_start or values.get('gantikan_terbuka'):
        previous = ' yang berlaku sejak ' + text(tanggal_tampil(open_start)) if open_start else ' sebelumnya'
        replacement = ('<label class="confirm"><input type="checkbox" name="gantikan_terbuka" value="1"'
                       + (' checked' if values.get('gantikan_terbuka') else '') + '>'
                       + 'Gantikan versi terbuka' + previous + '. Masa berlakunya berakhir sehari sebelum tanggal mulai baru.</label>'
                         '<p class="hint">Gunakan tanggal mulai yang akan datang untuk penggantian ini.</p>')
    return ('<div class="ppn">' + (f'<p class="alert" role="alert" tabindex="-1" autofocus>{text(error)}</p>' if error else '')
            + f'<form data-ppn-editor method="post" action="/pajak/{ident}/versi">' + web._hidden(csrf) + web._company_hidden(session)
            + f'<input type="hidden" name="versi_id" value="{version_id}"><input type="hidden" name="revisi" value="{revision}">'
            + '<p class="hint">Pilih penggunaan dan akun pajak, lalu lengkapi perhitungannya. Simpan hanya mencatat versi pajak; jurnal dibuat oleh transaksi yang menggunakannya.</p>'
            + '<section class="panel"><fieldset' + disabled + '><legend>' + ('Identitas dan masa berlaku' if new else 'Versi baru untuk perubahan ke depan')
            + '</legend><div class="form-grid">' + identity + date_fields + '</div>' + replacement + '</fieldset></section>'
            + '<section class="panel"><fieldset' + disabled + '><legend>Persentase dan perhitungan PPN</legend>'
            + '<div class="form-grid">' + treatment
            + field('tarif', 'Persentase dasar (%)', values, 'inputmode="decimal" maxlength="12"') + method + '</div>'
            + '<div class="tax-preview" role="status"><span>Persentase efektif</span><strong data-effective>Lengkapi perhitungan</strong><p class="hint" data-tax-formula>Isi persentase dasar dan faktor DPP sesuai rujukan.</p></div>'
            + '<p class="hint">Tarif nol ditulis 0. Kosongkan tarif untuk fasilitas, bukan objek, atau perlakuan yang belum ditetapkan.</p>'
            + '<details class="tax-reference"'+(' open'if error or values.get('metode')=='nilai_lain'else'')+'><summary>Rincian faktor DPP</summary><div class="form-grid">' + field('pembilang', 'Pembilang faktor DPP', values, 'inputmode="numeric" maxlength="10"')
            + field('penyebut', 'Penyebut faktor DPP', values, 'inputmode="numeric" maxlength="10"') + '</div>'
            + '<p class="hint">Untuk DPP umum, isi 1 dan 1. Untuk nilai lain, masukkan rasio persis dari rujukan. '
              'Untuk metode lainnya, kosongkan keduanya. Angka asli tetap digunakan untuk perhitungan transaksi.</p><p class="hint">Biaya multi-item dan Tagihan Pembelian saat ini menerima DPP umum. DPP nilai lain tersedia pada Faktur Jasa; dukungan diperiksa kembali di transaksi.</p></details></fieldset></section>'
            + '<section class="panel"><fieldset' + disabled + '><legend>Akun pajak dan rujukan</legend><div class="form-grid">'
            + field('akun', 'Akun pajak (kode akun)', values, f'list="{list_id}" maxlength="40" autocomplete="off"') + account_list
            + '<p class="hint" data-account-label>Belum dipetakan</p>'
            + '</div><details class="tax-reference"'+(' open'if error else'')+'><summary>Rujukan aturan dan pasal</summary><div class="form-grid">'+field('pasal', 'Pasal atau bagian aturan', values, 'maxlength="240"')
            + field('referensi', 'Tautan dokumen JDIH Kementerian Keuangan', values, 'type="url" maxlength="512"') + '</div></details>'
              '<p class="hint">Gunakan akun liabilitas untuk penjualan atau aset untuk pembelian. Cantumkan sumber resmi '
              'dan pasalnya untuk perlakuan yang sudah ditetapkan.</p><div class="tax-account-help"><p><strong>Pembelian:</strong> gunakan akun PPN Masukan yang sesuai. <strong>Penjualan:</strong> gunakan akun PPN Keluaran yang sesuai.</p><a href="/akun" target="_blank" rel="noopener">Periksa daftar akun di tab baru</a> · <a href="/akun/baru" target="_blank" rel="noopener">Siapkan akun melalui master akun</a><p class="hint">Jangan membuat akun ganda. Lengkapi akun yang belum ada melalui master; setelah tersimpan, masukkan kode akun di kolom ini. Isian pajak tetap ada.</p></div></fieldset></section>'
              '<div class="action-row"><button type="submit"' + disabled + '>Simpan versi</button>'
              '<a href="/pajak">Batal</a></div></form></div>'+view.SCRIPT)


async def paired_browser_form(request: Request):
    return await _browser_form(request, 24)


def paired_page(request, session, values=None, *, error='', status=200):
    with web._principal(session, read_snapshot=True) as conn:
        if not pair.ready(conn):raise HTTPException(503, 'PPN standar belum terpasang. Gunakan pengaturan lanjutan yang tersedia.')
        model=pair.family(conn);accounts=pair.account_choices(conn)
    values=values or pair_view.initial(model)
    content=pair_view.form(session,request.cookies.get('lajur_csrf',''),values,model=model,accounts=accounts,error=error)
    response=web._page('PPN standar',content,session);response.status_code=status;return response


def paired_stream(request,session,*,show_history=False):
    from . import pajak_pasangan_startup as contract
    if not contract.fixture_enabled():raise HTTPException(503,'PPN standar belum diaktifkan pada kontrak rilis ini.')
    csrf=request.cookies.get('lajur_csrf','')
    def load():
        with web._principal(session,read_snapshot=True)as conn:
            if not pair.ready(conn):raise HTTPException(503,'PPN standar belum terpasang.')
            model=pair.family(conn);accounts=pair.account_choices(conn)
        return (pair_view.history(model,session,csrf)if show_history and model else'')+pair_view.form(session,csrf,pair_view.initial(model),model=model,accounts=accounts)
    # The same field structure exists before any account/catalogue query.
    scaffold=pair_view.form(session,csrf,pair_view.initial(),loading=True)
    return web._stream_page('PPN standar',session,request,load,scaffold)


@router.get('/pajak/standar')
def paired_detail(request: Request):
    return paired_stream(request,session_for(request),show_history=True)


@router.post('/pajak/{ident}/pasangan')
def paired_save(request: Request,ident: UUID,data=Depends(paired_browser_form)):
    session=authorize(request,data)
    values={key:data.get(key,'') for key in pair.FIELDS};values.update(id=str(ident),revisi=data.get('revisi',''))
    try:
        params=pair.command(ident,data)
        with web._principal(session)as conn:
            if not pair.ready(conn):raise HTTPException(503,'PPN standar belum terpasang.')
            pair.save(conn,params)
    except pajak.IsianTidakValid as exc:return paired_page(request,session,values,error=str(exc),status=422)
    except psycopg.errors.InsufficientPrivilege:raise HTTPException(403,'Akses ditolak.')from None
    except (psycopg.errors.UniqueViolation,psycopg.errors.TooManyRows,psycopg.errors.ExclusionViolation):
        return paired_page(request,session,values,error='Identitas, revisi, atau masa berlaku berubah. Periksa pengaturan terbaru; tidak ada pasangan tersimpan sebagian.',status=409)
    except (psycopg.errors.InvalidParameterValue,psycopg.errors.CheckViolation,psycopg.errors.ForeignKeyViolation,psycopg.errors.NoDataFound):
        return paired_page(request,session,values,error='Periksa akun aktif perusahaan, rujukan dan masa berlaku kedua arah. Tidak ada perubahan sebagian.',status=422)
    except psycopg.OperationalError:
        # Keep the submitted IDs and values; an unknown acknowledgement is not rollback.
        accounts=dict(beli=[(values['akun_masukan'],'Pilihan terkirim; diverifikasi ulang saat Simpan')],jual=[(values['akun_keluaran'],'Pilihan terkirim; diverifikasi ulang saat Simpan')])
        body=pair_view.form(session,request.cookies.get('lajur_csrf',''),values,accounts=accounts,error='Hasil Simpan belum pasti. Kirim ulang isian dan identitas yang sama; jangan membuat pasangan baru.')
        response=web._page('Periksa Simpan PPN standar',body,session);response.status_code=503;return response
    return RedirectResponse('/pajak/standar',status_code=303)


@router.get('/pajak/baru')
def baru(request: Request):
    session = session_for(request)
    from . import pajak_pasangan_startup as contract
    if request.query_params.get('lanjutan')!='1'and contract.fixture_enabled():
        return paired_stream(request,session)
    csrf = request.cookies.get('lajur_csrf', '')
    ident, version_id = uuid4(), uuid4()
    args = session, csrf, ident, version_id, 0, {}

    def load():
        with web._principal(session, read_snapshot=True) as conn:
            accounts = account_choices(conn)
        return version_editor(*args, accounts=accounts)

    return web._stream_page('Tambah pajak PPN', session, request, load, version_editor(*args, loading=True), fixed=STYLES)


def history(session, csrf, ident, revision, values, active, page, rows=None):
    entries = []
    for mulai, sampai, end, treatment, rate, method, num, den, account, source, article in (rows or [])[:list_size()]:
        dates = f'{text(tanggal_tampil(mulai))}<small>' + (f's.d. {text(tanggal_tampil(end))}' if end else 'Tanpa tanggal akhir') + '</small>'
        if end and sampai is None:
            dates += '<small>Berakhir sebelum versi berikutnya</small>'
        dpp = text(pajak.METODE[method])
        if num is not None and den is not None:
            dpp += f' · {text(num)}/{text(den)}'
        elif method in ('khusus', 'belum_ditetapkan'):
            dpp += '<small>Belum dapat diterapkan</small>'
        nominal = '—' if rate is None else text(format(rate.normalize(), 'f').replace('.', ',')) + '%'
        source_line = ('<p>Sumber<br><span class="wrap">' + text(source) + '</span></p><p>Bagian<br>' + text(article) + '</p>'
                       if source else '<p>Rujukan belum ditetapkan.</p>')
        cells=[dates,text(pajak.PERLAKUAN[treatment]),nominal,dpp+'<small>Efektif '+text(view.effective(rate,method,num,den))+'</small>','<details class="row-details"><summary>Akun dan rujukan</summary><p>Akun PPN<br>'+ (text(account)if account else'Belum dipetakan')+'</p>'+source_line+'</details>']
        # (tenant, pajak_id, mulai) is an immutable UNIQUE version key in SQL006.
        entries.append(mobile.record_row(cells,labels=('Masa berlaku','Perlakuan','Tarif nominal','Metode / faktor DPP','Rincian'),row_key='versi-pajak:'+str(ident)+':mulai:'+str(mulai)))
    if rows is None:entries.append('<tr><td colspan="5" role="status">Memuat riwayat versi PPN…</td></tr>')
    if rows == []:
        entries.append('<tr><td colspan="5" class="empty">Tidak ada versi pada halaman ini.</td></tr>')
    identity = ('<p class="wrap"><strong>' + text(values.get('nama')) + '</strong> · ' + text(values.get('kode'))
                + ' · ' + text(pajak.ARAH.get(values.get('arah'), '')) + '</p>') if values else ''
    status = ('Aktif' if active else 'Diarsipkan') if rows is not None else 'Memuat status'
    status_form = (f'<form method="post" action="/pajak/{ident}/status">' + web._hidden(csrf) + web._company_hidden(session)
                   + f'<input type="hidden" name="revisi" value="{revision}"><input type="hidden" name="aktif" value="{int(not active)}">'
                   + '<button class="subtle" type="submit"' + (' disabled' if rows is None else '') + '>'
                   + ('Arsipkan aturan' if active else 'Aktifkan kembali') + '</button></form>')
    return (mobile.STYLE+'<div class="ppn"><section class="panel">' + identity + '<div class="action-row"><span class="badge-status">'
            + 'Status katalog · ' + status + '</span>' + status_form + '</div><p class="hint">Ubah perhitungan atau akun dengan menambah versi baru. Transaksi lama tetap menyimpan versi dan jurnal asalnya.</p>'
            + table('Riwayat versi PPN', ('Masa berlaku', 'Perlakuan', 'Tarif nominal', 'Metode / faktor DPP', 'Rincian'),
                    ''.join(entries)).replace('<table>','<table data-record-list data-list-primary>',1)
            + navigate(f'/pajak/{ident}', page, bool(rows and len(rows) > list_size()), {})
            + mobile.SCRIPT+'</section></div>')


@router.get('/pajak/{ident}')
def detail(request: Request, ident: UUID, page: int = 1):
    session = session_for(request)
    from . import pajak_pasangan_startup as contract
    if contract.fixture_enabled():
        with web._principal(session,read_snapshot=True)as conn:
            if pair.ready(conn) and pair.linked(conn,ident):return RedirectResponse('/pajak/standar',status_code=303)
    if not 1 <= page <= 100000:
        raise HTTPException(422, 'Halaman tidak valid.')
    csrf = request.cookies.get('lajur_csrf', '')
    version_id = uuid4()
    fixed = STYLES

    def load():
        with web._principal(session, read_snapshot=True) as conn:
            rule = conn.execute('SELECT kode,nama,arah,aktif,revisi FROM lajur.pajak WHERE id=%s', (ident,)).fetchone()
            if not rule:
                return '<section class="panel"><p>Aturan tidak tersedia di perusahaan ini.</p></section>'
            code, name, direction, active, revision = rule
            values = dict(kode=code, nama=name, arah=direction)
            rows = conn.execute("""SELECT mulai,sampai,COALESCE(sampai,lead(mulai) OVER (
                    PARTITION BY perusahaan_id,pajak_id ORDER BY mulai) - 1),perlakuan,tarif,
                    metode,pembilang,penyebut,akun,referensi,pasal
                FROM lajur.versi_pajak WHERE pajak_id=%s ORDER BY mulai DESC LIMIT %s OFFSET %s""",
                (ident, list_size() + 1, list_offset(page))).fetchall()
            content = history(session, csrf, ident, revision, values, active, page, rows)
            if active:
                content += version_editor(session, csrf, ident, version_id, revision, values,
                                          accounts=account_choices(conn, direction),
                                          open_start=latest_open_start(conn, ident))
        return content

    shell = (history(session, csrf, ident, 1, {}, True, page)
             + version_editor(session, csrf, ident, version_id, 1, {}, loading=True))
    return web._stream_page('Detail aturan PPN', session, request, load, shell, fixed=fixed)


def latest_open_start(conn, ident):
    row = conn.execute('''SELECT mulai,sampai FROM lajur.versi_pajak WHERE pajak_id=%s
                          ORDER BY mulai DESC LIMIT 1''', (ident,)).fetchone()
    return row[0] if row and row[1] is None else None


def retained_form(session, data, ident, version_id, revision, values, message, status):
    with web._principal(session, read_snapshot=True) as conn:
        open_start = latest_open_start(conn, ident) if revision else None
        accounts = account_choices(conn, values.get('arah'))
    body = STYLES + version_editor(session, data['csrf'], ident, version_id, revision, values,
                                  error=message, open_start=open_start, accounts=accounts)
    if revision:
        body += f'<p><a href="/pajak/{ident}">Lihat detail terbaru</a></p>'
    response = web._page('Periksa versi PPN', body, session)
    response.status_code = status
    return response


@router.post('/pajak/{ident}/versi')
def tambah_versi(request: Request, ident: UUID, data=Depends(browser_form)):
    session = authorize(request, data)
    with web._principal(session,read_snapshot=True)as conn:
        if pair.ready(conn) and pair.linked(conn,ident):raise HTTPException(409,'Gunakan satu Simpan pada pengaturan PPN standar agar kedua arah tetap sinkron.')
    revision = revision_from(data)
    try:
        version_id = UUID(data.get('versi_id', ''))
    except ValueError:
        raise HTTPException(422, 'Identitas versi tidak valid.') from None
    values = {key: data.get(key, '') for key in FIELDS}
    values['gantikan_terbuka'] = data.get('gantikan_terbuka') == '1'
    try:
        params = pajak.parameters(pajak.form_values(data))
        with web._principal(session) as conn:
            conn.execute('SELECT lajur.tambah_versi_pajak(' + ','.join(['%s'] * 17) + ')',
                         (ident, revision, *params[:3], version_id, *params[3:]))
    except pajak.IsianTidakValid as exc:
        return retained_form(session, data, ident, version_id, revision, values, str(exc), 422)
    except psycopg.errors.NoDataFound:
        raise HTTPException(404, 'Aturan tidak tersedia.') from None
    except psycopg.errors.InsufficientPrivilege:
        raise HTTPException(403, 'Akses ditolak.') from None
    except (psycopg.errors.TooManyRows, psycopg.errors.UniqueViolation, psycopg.errors.ExclusionViolation):
        return retained_form(session, data, ident, version_id, revision, values,
                             'Kode, tanggal berlaku, atau revisi bertentangan dengan versi tersimpan. Periksa riwayat aturan.', 409)
    except (psycopg.errors.InvalidParameterValue, psycopg.errors.CheckViolation, psycopg.errors.ForeignKeyViolation):
        return retained_form(session, data, ident, version_id, revision, values,
                             'Periksa masa berlaku, penggantian versi terbuka, rujukan, dan akun sesuai arah transaksi.', 422)
    return RedirectResponse(f'/pajak/{ident}', status_code=303)


@router.post('/pajak/{ident}/status')
def ubah_status(request: Request, ident: UUID, data=Depends(browser_form)):
    session = authorize(request, data)
    revision = revision_from(data)
    if revision < 1 or data.get('aktif') not in ('0', '1'):
        raise HTTPException(422, 'Status aturan tidak valid.')
    try:
        with web._principal(session) as conn:
            paired=pair.family(conn)if pair.ready(conn)and pair.linked(conn,ident)else None
            ids=(paired['beli_id'],paired['jual_id'])if paired else(ident,)
            if paired and not paired['synchronized']:raise psycopg.errors.TooManyRows('Pair revision changed')
            for root in ids:conn.execute('SELECT lajur.status_pajak(%s,%s,%s)', (root, revision, data['aktif'] == '1'))
    except psycopg.errors.NoDataFound:
        raise HTTPException(404, 'Aturan tidak tersedia.') from None
    except (psycopg.errors.InvalidParameterValue, psycopg.errors.TooManyRows) as exc:
        if isinstance(exc, psycopg.errors.TooManyRows):
            status, message = 409, 'Aturan sudah berubah. Periksa status versi terbaru.'
        else:
            status, message = 422, 'Status belum dapat diubah. Periksa apakah akun PPN masih aktif dan sesuai arah transaksi.'
        response = web._page('Periksa status aturan', STYLES + '<div class="ppn"><p class="alert" role="alert">'
                             + message + f'</p><a href="/pajak/{ident}">Kembali ke detail aturan</a></div>', session)
        response.status_code = status
        return response
    except psycopg.errors.InsufficientPrivilege:
        raise HTTPException(403, 'Akses ditolak.') from None
    return RedirectResponse(f'/pajak/{ident}', status_code=303)

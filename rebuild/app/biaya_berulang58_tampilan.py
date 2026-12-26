"""Read-only recurring-expense schedule screens; no scheduling or database work."""
from datetime import date, datetime, timezone
from html import escape
from uuid import UUID
from zoneinfo import ZoneInfo

from . import biaya69_tampilan as ui69
from . import daftar_transaksi_mobile as mobile
from .jurnal import JurnalTidakValid, nilai_minor
from .kas_bank import rupiah
from .tampilan_tanggal import tanggal_tampil, waktu_tampil

BASE = '/biaya/berulang'
WORKER_MAX_AGE_SECONDS = 180
_STATUS = {'aktif': ('Aktif', 'info'), 'dijeda': ('Dijeda', 'neutral'),
           'selesai': ('Selesai', 'success'), 'tertahan': ('Tertahan', 'warning'),
           'dihentikan': ('Dihentikan', 'neutral')}
_REASON = {'periode': 'Periode pembukuan tertutup atau tanggal belum dapat dibukukan.',
           'akun': 'Akun biaya perlu diperiksa.',
           'penerima': 'Penerima biaya perlu diperiksa.',
           'pajak': 'Pengaturan pajak belum sesuai untuk tanggal kejadian. Buka Ubah jadwal untuk memeriksa pajak pembelian dan perlakuan PPN.',
           'data': 'Isian jadwal atau item biaya perlu diperiksa.',
           'identitas': 'Konfigurasi Sistem perusahaan perlu diperiksa.'}
_WORKER_REASON = {'transport': 'Koneksi pelaksana otomatis mengalami gangguan.',
                  'konfigurasi': 'Konfigurasi pelaksana otomatis perlu diperiksa.',
                  'metadata': 'Versi pelaksana otomatis perlu diperiksa.'}
_ACTION = {'buat': 'Jadwal dibuat', 'ubah': 'Jadwal diubah', 'jeda': 'Jadwal dijeda',
           'aktifkan': 'Jadwal dilanjutkan', 'hapus': 'Jadwal dihentikan'}


def _e(value):
    return escape(str(value), quote=True)


def _uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def _link(base, ident, label, suffix='', css=''):
    key = _uuid(ident)
    if key is None:
        return _e(label)
    return ('<a' + (' class="' + css + '"' if css else '') + ' href="' + base + '/' + key
            + suffix + '">' + _e(label) + '</a>')


def _day(value):
    return _e(tanggal_tampil(value))


def _timestamp(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            return None
    return None


def _time(value):
    parsed = _timestamp(value)
    return _e(waktu_tampil(parsed)) if parsed is not None else '—'


def _utc_now():
    return datetime.now(timezone.utc)


def _worker_info(state):
    """A fresh heartbeat confirms the executor, never the success of an occurrence."""
    worker = state.get('worker')
    if not isinstance(worker, dict):
        return False, 'Pelaksana otomatis belum terkonfirmasi baru-baru ini.', None
    stamp = _timestamp(worker.get('diperiksa_pada'))
    valid_stamp = stamp is not None and stamp.tzinfo is not None
    age = (_utc_now() - stamp).total_seconds() if valid_stamp else None
    fresh = age is not None and 0 <= age <= WORKER_MAX_AGE_SECONDS
    if not fresh:
        return False, 'Pelaksana otomatis belum terkonfirmasi baru-baru ini.', stamp
    if worker.get('status') != 'siap' or worker.get('alasan') != '':
        return False, _WORKER_REASON.get(worker.get('alasan'),
                                       'Kesiapan pelaksana otomatis perlu diperiksa.'), stamp
    return True, 'Pelaksana otomatis terkonfirmasi. Hasil setiap kejadian ada pada riwayat.', stamp


def _status(state):
    label, kind = _STATUS.get(state.get('status'), ('Status perlu diperiksa', 'warning'))
    return ui69.badge(label, kind)


def _money(items):
    """Use canonical money precision; invalid inputs are not silently rounded."""
    if not isinstance(items, list) or not items:
        return None
    try:
        return sum(nilai_minor(item['jumlah']) for item in items)
    except (JurnalTidakValid, KeyError, TypeError):
        return None


def _amount(items):
    value = _money(items)
    return _e(rupiah(value)) if value is not None else 'Nilai perlu diperiksa'


def _interval(value):
    return str(value) + ' bulan' if type(value) is int and 1 <= value <= 120 else 'Perlu diperiksa'


def _next(state):
    status = state.get('status')
    if status in ('dijeda', 'dihentikan'):
        return '<strong>Tidak dijalankan</strong><span class="biaya-cell-note">Jadwal ' + status + '.</span>'
    if status == 'selesai':
        return 'Tidak ada<span class="biaya-cell-note">Jadwal selesai.</span>'
    day = state.get('tanggal_berikutnya')
    if not day:
        return 'Belum tersedia'
    note = 'Belum terbentuk · perlu diperiksa' if status == 'tertahan' else 'Menunggu tanggal pelaksanaan'
    try:
        parsed = day if type(day) is date else date.fromisoformat(day)
        if status == 'aktif' and parsed <= _utc_now().astimezone(ZoneInfo('Asia/Jakarta')).date():
            note = 'Menunggu pemrosesan'
    except (ValueError, TypeError):
        note = 'Tanggal perlu diperiksa'
    return _day(day) + '<span class="biaya-cell-note">' + note + '</span>'


def _last(event):
    if not isinstance(event, dict):
        return 'Belum ada pelaksanaan'
    result = 'Biaya terbentuk' if event.get('jenis') == 'berhasil' else 'Belum berhasil'
    markup = '<strong>' + result + '</strong><span class="biaya-cell-note">' + _day(event.get('tanggal')) + '</span>'
    if event.get('jenis') == 'berhasil':
        markup += '<span class="biaya-cell-note">' + _link('/biaya/dokumen', event.get('dokumen_id'),
                                                             event.get('nomor_dokumen') or 'Buka Biaya') + '</span>'
    elif event.get('jenis') == 'gagal':
        markup += '<span class="biaya-cell-note">' + _e(_REASON.get(event.get('alasan'), 'Penyebab perlu diperiksa.')) + '</span>'
    return markup


def _scope_note():
    return ('<p class="berulang-scope"><strong>Bayar Nanti.</strong> '
            'Jadwal membentuk Biaya terutang. Pembayaran dicatat terpisah pada Biaya yang terbentuk. '
            'Aturan PPN ada pada setiap item; versi pajak mengikuti tanggal kejadian terjadwal. '
            'Nominal isian belum tentu total utang bila harga belum termasuk PPN. '
            'Pajak yang sudah dicatat tetap mengikuti snapshot pada Biaya hasil.</p>')


def _tax_instruction(item):
    mode=item.get('mode_pajak','tanpa_pajak')
    if mode=='tanpa_pajak':return 'Tanpa PPN'
    label={'termasuk':'Harga termasuk PPN','belum_termasuk':'Harga belum termasuk PPN'}.get(mode)
    if label is None:return 'Aturan PPN perlu diperiksa'
    tax=item.get('pajak_label')or item.get('nama_pajak')or('ID pajak '+str(item['pajak_id'])if item.get('pajak_id')else'Pajak pembelian belum tersedia')
    treatment={'masukan':'Catat sebagai PPN Masukan','beban':'PPN menjadi biaya'}.get(item.get('kredit_ppn'),'Perlakuan PPN perlu diperiksa')
    return label+' · '+tax+' · '+treatment


def _table(rows):
    headings = ('Nomor jadwal / keterangan', 'Nominal isian per kejadian', 'Ulang setiap',
                'Pelaksanaan berikutnya', 'Pelaksanaan terakhir', 'Status jadwal')
    body = ''
    for state in rows or ():
        row = state['jadwal']
        ready, message, stamp = _worker_info(state)
        warning = ('<span class="biaya-cell-note berulang-worker-warning">'
                   + _e(message) + '</span>') if not ready and state.get('status') in ('aktif', 'tertahan') else ''
        first=_link(BASE,row.get('akar_id'),row.get('nomor')or'Jadwal biaya',css='biaya-number')+'<span class="biaya-cell-note">'+_e(row.get('referensi')or'—')+'</span>'
        cells=[(first,{'data-label':headings[0]}),(_amount(row.get('item')),{'class':'biaya-money','data-label':headings[1]}),(_e(_interval(row.get('interval_bulan'))),{'data-label':headings[2]}),(_next(state),{'data-label':headings[3]}),(_last(state.get('pelaksanaan_terakhir')),{'data-label':headings[4]}),(_status(state)+warning,{'data-label':headings[5]})]
        status_label,status_kind=_STATUS.get(state.get('status'),('Status perlu diperiksa','warning'))
        next_day=tanggal_tampil(state['tanggal_berikutnya'])if state.get('tanggal_berikutnya')else'Tidak ada'
        if state.get('status')in('dijeda','dihentikan'):next_day='Tidak dijalankan'
        last=state.get('pelaksanaan_terakhir')or{}
        note='Berikutnya: '+next_day+(' · Terakhir: '+tanggal_tampil(last['tanggal'])if last.get('tanggal')else'')
        if not ready and state.get('status')in('aktif','tertahan'):note+=' · '+message
        amount=_money(row.get('item'))
        body+=mobile.row(cells,day=None,url=BASE+'/'+str(row.get('akar_id')),number=row.get('nomor')or'Jadwal biaya',party=row.get('referensi')or'Biaya Berulang',amount=rupiah(amount)if amount is not None else'Nilai perlu diperiksa',status=status_label,status_kind=status_kind,marker='Nominal isian · Setiap '+_interval(row.get('interval_bulan')),balance=note)
    if rows is None:
        body = '<tr><td colspan="6" role="status">Memuat jadwal Biaya Berulang…</td></tr>'
    elif not rows:
        body = '<tr><td colspan="6" class="biaya-empty">Belum ada jadwal Biaya Berulang.</td></tr>'
    return (mobile.STYLE+'<div class="table-wrap berulang-list-table" tabindex="0" role="region" aria-label="Daftar jadwal Biaya Berulang">'
            '<table class="biaya-table biaya-responsive-table berulang-table" data-transaction-list data-list-primary><thead><tr>'
            + ''.join('<th scope="col">' + title + '</th>' for title in headings)
            + '</tr></thead><tbody>' + body + '</tbody></table></div>')



def _internal_html(value):
    """Only root-generated controls/filters belong here; never pass raw user HTML."""
    if not isinstance(value, str):
        raise TypeError('Markup internal harus berupa teks.')
    return value


def list_panel(rows=None, *, filter_html='', pager_html=''):
    """Render a server page; trusted filter/pager markup is generated by routes."""
    filter_html, pager_html = _internal_html(filter_html), _internal_html(pager_html)
    return (STYLES + ui69.tabs('berulang') + '<div class="biaya-surface biaya-berulang">'
            '<div class="biaya-page-header"><div>'
            '<p>Jadwalkan pembentukan transaksi biaya dan periksa hasil pelaksanaannya.</p></div>'
            '<div class="biaya-toolbar"><a class="biaya-action" aria-label="Tambah Biaya Berulang" href="' + BASE + '/baru">'
            + ui69.icon('plus') + 'Tambah Biaya</a></div></div>' + _scope_note()
            + filter_html + '<section class="panel">' + _table(rows) + pager_html + mobile.SCRIPT + '</section>'
            '<p class="muted">Aktif menunjukkan status jadwal, bukan jaminan pelaksana sedang sehat. '
            'Semua Biaya hasil, termasuk yang berulang, tetap ada dalam daftar Biaya.</p></div>')


def _count(value):
    return str(value) if type(value) is int and value >= 0 else 'Belum tersedia'


def _counts(state):
    counts = state.get('counts') if isinstance(state.get('counts'), dict) else {}
    success = counts.get('berhasil', state.get('ordinal_berhasil'))
    cells = [('Biaya berhasil terbentuk', success), ('Kejadian gagal unik', counts.get('gagal')),
             ('Kejadian tertunda', counts.get('tertunda'))]
    return ('<dl class="biaya-metrics berulang-counts" aria-label="Jumlah kejadian jadwal ini">'
            + ''.join('<div class="biaya-metric"><dt>' + label + '</dt><dd>' + _count(value)
                      + '</dd></div>' for label, value in cells)
            + '</dl><p class="muted">Jumlah mencakup seluruh kejadian jadwal ini, termasuk riwayat pada halaman lain.</p>')


def _items(rows):
    body = ''
    for i, row in enumerate(rows or (), 1):
        tags = row.get('tag') if isinstance(row.get('tag'), list) else []
        payee = row.get('nama_penerima') or row.get('penerima_label') or 'Penerima tersimpan'
        account = row.get('akun_beban_label') or row.get('akun_beban') or '—'
        tempo = row.get('tempo_hari')
        due = str(tempo) + ' hari dari tanggal kejadian terjadwal' if type(tempo) is int and tempo >= 0 else 'Tempo perlu diperiksa'
        body += ('<tr><td>' + str(i) + '</td><td>' + _e(row.get('uraian') or '—')
                 + '<span class="biaya-cell-note">' + _e(payee) + '</span>'
                 + '<span class="biaya-cell-note">Aturan PPN jadwal: ' + _e(_tax_instruction(row)) + '</span></td><td>' + _e(account)
                 + '</td><td>' + _e(due) + '</td><td>' + _e(', '.join(str(x) for x in tags) or '—')
                 + '</td><td class="biaya-money">' + _amount([row]) + '</td></tr>')
    return ('<div class="table-wrap" tabindex="0" role="region" aria-label="Item jadwal Biaya Berulang">'
            '<table class="biaya-table berulang-item-table"><thead><tr>'
            '<th scope="col">Item</th><th scope="col">Uraian / penerima</th><th scope="col">Akun beban</th>'
            '<th scope="col">Jatuh tempo</th><th scope="col">Tag</th><th scope="col">Nominal isian</th>'
            '</tr></thead><tbody>' + body + '</tbody></table></div>'
            '<p class="muted">Jatuh tempo dihitung dari tanggal kejadian terjadwal, bukan tanggal diproses oleh Sistem.</p>')


def _events(events):
    entries = ''
    for event in events:
        ordinal = event.get('ordinal')
        heading = 'Kejadian ' + str(ordinal) if type(ordinal) is int and ordinal > 0 else 'Pelaksanaan'
        good = event.get('jenis') == 'berhasil'
        identity=_uuid(event.get('id'))
        key=' data-row-key="'+_e('pelaksanaan-biaya:'+identity)+'"'if identity else''
        entries += ('<li data-record-row'+key+'><div class="berulang-event-heading"><strong>' + heading + ' · ' + _day(event.get('tanggal'))
                    + '</strong>' + ui69.badge('Berhasil' if good else 'Belum berhasil', 'success' if good else 'warning')
                    + '</div><p>' + ('Biaya terutang terbentuk.' if good else _e(_REASON.get(event.get('alasan'), 'Penyebab perlu diperiksa.')))
                    + '</p><p class="muted">Sistem perusahaan · ' + _time(event.get('waktu')) + '</p>')
        if good:
            entries += '<p>' + _link('/biaya/dokumen', event.get('dokumen_id'), event.get('nomor_dokumen') or 'Buka Biaya hasil')
            if _uuid(event.get('jurnal_id')):
                entries += ' · ' + _link('/jurnal', event.get('jurnal_id'), event.get('nomor_jurnal') or 'Lihat jurnal')
            entries += '</p>'
        entries += '</li>'
    return '<ol class="berulang-events" data-record-items data-list-items data-list-primary>' + entries + '</ol>' if entries else '<p class="biaya-empty">Belum ada riwayat pelaksanaan.</p>'


def _versions(versions, pager_html=''):
    entries = ''
    for row in versions:
        version = row.get('versi')
        title = 'Versi ' + str(version) if type(version) is int and version > 0 else 'Perubahan jadwal'
        actor = row.get('aktor_label')
        identity=_uuid(row.get('id'))
        key=' data-row-key="'+_e('versi-biaya:'+identity)+'"'if identity else''
        entries += ('<li data-record-row'+key+'><strong>' + title + '</strong> · ' + _e(_ACTION.get(row.get('aksi'), 'Perubahan tercatat'))
                    + '<p>' + _e(row.get('referensi') or '—') + '</p><p class="muted">'
                    + _time(row.get('waktu')) + (' · ' + _e(actor) if actor else '') + '</p></li>')
    return ('<details class="biaya-history"><summary>' + ui69.icon('history') + 'Riwayat perubahan jadwal</summary><div>'
            + ('<ol data-record-items data-list-items data-list-primary>' + entries + '</ol>' if entries else '<p>Belum ada riwayat perubahan.</p>') + pager_html + '</div></details>')


def detail_panel(state, events=(), versions=(), *, actions_html='', event_pager_html='', version_pager_html=''):
    """Render authorized state; HTML arguments are trusted route-generated markup.

    History pagers are adjacent to their own lists so the existing mobile
    list_paging_client resolver never walks into another list or editor.
    """
    actions_html = _internal_html(actions_html)
    event_pager_html = _internal_html(event_pager_html)
    version_pager_html = _internal_html(version_pager_html)
    if state is None:
        return (STYLES + mobile.STYLE + ui69.tabs('berulang') + '<section class="panel biaya-surface biaya-berulang">'
                '<h2>Jadwal Biaya Berulang</h2><p role="status">Memuat rincian jadwal…</p></section>')
    row = state['jadwal']
    ready, message, stamp = _worker_info(state)
    root = _uuid(row.get('akar_id'))
    edit = (_link(BASE, root, 'Ubah jadwal', suffix='/ubah', css='biaya-secondary')
            if root and state.get('status') != 'dihentikan' and row.get('aksi') != 'hapus' else '')
    worker = ('<div class="berulang-worker' + ('' if ready else ' berulang-worker-warning') + '" role="status">'
              + '<strong>Pelaksana otomatis</strong><p>' + _e(message) + '</p>'
              + ('<p class="muted">Pemeriksaan terakhir: ' + _time(stamp) + '.</p>' if stamp else '') + '</div>')
    last = state.get('pelaksanaan_terakhir')
    hold = ('<p class="berulang-hold" role="status">Kejadian belum terbentuk: '
            + _e(_REASON.get((last or {}).get('alasan'), 'Penyebab perlu diperiksa.')) + '</p>') if state.get('status') == 'tertahan' else ''
    return (STYLES + mobile.STYLE + ui69.tabs('berulang') + '<div class="biaya-surface biaya-berulang">'
            '<div class="biaya-page-header"><div><h2>' + _e(row.get('nomor') or 'Jadwal biaya') + '</h2>'
            '<p>' + _e(row.get('referensi') or '—') + '</p>' + _status(state) + '</div>'
            '<div class="biaya-toolbar">' + edit + actions_html + '</div></div>' + _scope_note()
            + '<section class="panel"><h2>Ringkasan jadwal</h2><dl class="berulang-summary">'
            '<div><dt>Nominal isian setiap kejadian</dt><dd>' + _amount(row.get('item')) + '</dd></div>'
            '<div><dt>Ulang setiap</dt><dd>' + _e(_interval(row.get('interval_bulan'))) + '</dd></div>'
            '<div><dt>Mulai</dt><dd>' + _day(row.get('mulai')) + '</dd></div>'
            '<div><dt>Selesai</dt><dd>' + (_day(row['selesai']) if row.get('selesai') else 'Tanpa tanggal selesai') + '</dd></div>'
            '<div><dt>Pelaksanaan berikutnya</dt><dd>' + _next(state) + '</dd></div>'
            '<div><dt>Pelaksanaan terakhir</dt><dd>' + _last(last) + '</dd></div>'
            '<div><dt>Pelaksana</dt><dd>Sistem perusahaan</dd></div></dl>' + worker + hold + _counts(state)
            + '</section><section class="panel"><h2>Aturan item pada jadwal</h2><p class="muted">Nilai dan aturan pajak ini adalah instruksi jadwal. Pajak serta total utang aktual dapat diperiksa pada setiap Biaya hasil; perubahan katalog tidak mengubah snapshot yang sudah dicatat.</p>' + _items(row.get('item'))
            + '</section><section class="panel"><h2>Riwayat pelaksanaan</h2>'
            '<p class="muted">Ubah atau Hapus Biaya hasil tidak menjalankan ulang kejadian jadwal yang sudah berhasil.</p>'
            + _events(events) + event_pager_html + '</section>' + _versions(versions, version_pager_html) + '</div>'+(mobile.SCRIPT if root else''))


STYLES = ui69.STYLES + '''<style>
@media screen and (min-width:761px){
 .biaya-berulang .berulang-list-table table.berulang-table{min-width:1125px;table-layout:auto}
 .biaya-berulang .berulang-list-table .berulang-table :is(th,td){overflow-wrap:normal;word-break:normal}
 .biaya-berulang .berulang-list-table .berulang-table :is(th,td):nth-child(1){min-width:220px}
 .biaya-berulang .berulang-list-table .berulang-table :is(th,td):nth-child(2){min-width:210px}
 .biaya-berulang .berulang-list-table .berulang-table :is(th,td):nth-child(3){min-width:105px;white-space:nowrap}
 .biaya-berulang .berulang-list-table .berulang-table :is(th,td):nth-child(4){min-width:180px}
 .biaya-berulang .berulang-list-table .berulang-table :is(th,td):nth-child(5){min-width:200px}
 .biaya-berulang .berulang-list-table .berulang-table :is(th,td):nth-child(6){min-width:210px}
 .biaya-berulang .berulang-list-table .berulang-table :is(.biaya-number,.biaya-status){white-space:nowrap;overflow-wrap:normal}
 .biaya-berulang .berulang-list-table .berulang-table .biaya-cell-note{overflow-wrap:anywhere}
}

.biaya-berulang .berulang-scope{padding:14px 16px;background:var(--soft,#edf3ee);color:var(--muted,#53665b);border:1px solid var(--line,#d4dfd7);border-radius:10px;font-size:14px;margin:0 0 20px}
.biaya-berulang .berulang-scope strong{color:var(--ink,#1b3027)}
.biaya-berulang .berulang-table{min-width:960px}.biaya-berulang .berulang-table td:first-child{min-width:180px;max-width:250px}.biaya-berulang .berulang-table td:nth-child(4),.biaya-berulang .berulang-table td:nth-child(5){min-width:170px}.biaya-berulang .berulang-table td:last-child{min-width:170px}
.biaya-berulang .berulang-summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px 22px;margin:0 0 22px}
.biaya-berulang .berulang-summary>div{min-width:0}.biaya-berulang .berulang-summary dt{font-size:12px;color:var(--muted,#53665b);margin:0 0 5px}.biaya-berulang .berulang-summary dd{margin:0;color:var(--ink,#1b3027);font-weight:650;font-variant-numeric:tabular-nums}
.biaya-berulang .berulang-summary .biaya-cell-note{display:block;margin-top:5px;font-size:13px;font-weight:400;color:var(--muted,#53665b)}
.biaya-berulang .berulang-worker{border-top:1px solid var(--line,#d4dfd7);padding:16px 0 0}.biaya-berulang .berulang-worker p{margin:5px 0;font-size:14px}
.biaya-berulang .berulang-worker-warning,.biaya-berulang .berulang-hold{color:var(--biaya-warning,#755111)}
.biaya-berulang .berulang-hold{background:var(--biaya-warning-bg,#fff6de);padding:12px 14px;border-radius:8px;line-height:1.5}
.biaya-berulang .berulang-counts dd{font-size:22px}.biaya-berulang .berulang-counts+.muted{font-size:13px}
.biaya-berulang .berulang-item-table{min-width:780px}
.biaya-berulang .berulang-events{padding-left:22px;margin:0}.biaya-berulang .berulang-events>li{padding:0 0 16px;margin:0 0 16px;border-bottom:1px solid var(--line,#d4dfd7)}.biaya-berulang .berulang-events>li:last-child{padding-bottom:0;margin-bottom:0;border:0}.biaya-berulang .berulang-events p{margin:7px 0;font-size:14px}.biaya-berulang .berulang-event-heading{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}
html[data-theme=dark] main .biaya-berulang .berulang-hold{background:var(--biaya-warning-bg)!important;color:var(--biaya-warning)!important}
@media(max-width:760px){.biaya-berulang .berulang-summary{grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.biaya-berulang .berulang-summary>div:first-child{grid-column:1/-1}.biaya-berulang .berulang-summary dd{font-size:14px}.biaya-berulang .berulang-scope{padding:12px 13px}.biaya-berulang .berulang-counts{grid-template-columns:minmax(0,1fr)}.biaya-berulang .berulang-counts>.biaya-metric:first-child{grid-column:auto}.biaya-berulang .berulang-event-heading{display:block}.biaya-berulang .berulang-event-heading>.biaya-status{margin-top:7px}}
</style>'''

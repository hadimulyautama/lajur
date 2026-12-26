"""Shared presentation context and safe GET ancestors; no business mutations."""
from contextvars import ContextVar
from contextlib import contextmanager
from html import escape
from urllib.parse import urlsplit, parse_qsl
import re

_request = ContextVar('lajur_header_request', default=('', 'GET', ''))
_header_query = ContextVar('lajur_header_query', default='')

@contextmanager
def page_context(path, query=''):
    """Use the server-known GET editor while rendering a nonredirecting form POST.

    query names the list a document belongs to when its own address cannot.
    """
    token = _request.set((path, 'GET', ''))
    query_token = _header_query.set(query)
    try:
        yield
    finally:
        _header_query.reset(query_token)
        _request.reset(token)

class HeaderRequestContext:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        headers = dict(scope.get('headers', []))
        referer = headers.get(b'referer', b'').decode('latin1')
        ref = urlsplit(referer)
        host = headers.get(b'host', b'').decode('latin1')
        routes = getattr(scope.get('app'), 'routes', ())
        def is_get(path):
            if not path or not route(path)[0]: return False
            for r in routes:
                if 'GET' not in getattr(r, 'methods', ()): continue
                match = r.path_regex.fullmatch(path)
                if not match: continue
                # FastAPI regexes are often generic [^/]+ even for UUID parameters.
                # A matching pattern alone must not turn a POST literal into a GET parent.
                valid = True
                for field in getattr(getattr(r, 'dependant', None), 'path_params', ()):
                    try:
                        _, errors = field.validate(match.groupdict().get(field.alias), {}, loc=('path', field.alias))
                        if errors: valid = False; break
                    except (TypeError, ValueError):
                        valid = False; break
                if valid: return True
            return False
        safe_ref = ref.path if scope.get('method') != 'GET' and ref.scheme in ('https', 'http') and ref.netloc == host and is_get(ref.path) and route(ref.path)[0] == route(scope.get('path', ''))[0] else ''
        path = scope.get('path', '')
        if scope.get('method') != 'GET' and not safe_ref:
            parent = path.rsplit('/', 1)[0]
            candidates = [path]
            if path.endswith('/buat'): candidates.insert(0, route(path)[0] + '/baru')
            asset_action = re.fullmatch(r'/(aset-tetap|pembelian-aset|penawaran-aset)/(' + _UUID + r')/(?:aksi|simpan)/([a-z_]+)', path)
            if asset_action:
                base = '/' + asset_action[1] + '/' + asset_action[2]
                candidates.insert(0, '/' + asset_action[1] + '/baru' if asset_action[3] == 'tambah' else base + '/form/' + asset_action[3])
            proof_action = re.fullmatch(r'/pembelian-aset/(' + _UUID + r')/bukti/(' + _UUID + r')/aksi/([a-z_]+)', path)
            if proof_action:
                collection = '/pembelian-aset/' + proof_action[1] + '/bukti'
                candidates.insert(0, collection + '/baru' if proof_action[3] == 'catat' else collection + '/' + proof_action[2] + '/form/' + proof_action[3])
            if path.endswith('/koreksi'): candidates.append(parent + '/ubah')
            if re.fullmatch(r'/penjualan/barang/simpan/' + _UUID + r'(?:/pratinjau)?', path):
                candidates.insert(0, '/penjualan/barang/baru')
            if re.fullmatch(r'/manufaktur/konversi/simpan/' + _UUID + r'(?:/pratinjau)?', path):
                candidates.insert(0, '/manufaktur/konversi/baru')
            if re.fullmatch(r'/manufaktur/konversi/pengaturan/simpan/' + _UUID + r'(?:/pratinjau)?', path):
                candidates.insert(0, '/manufaktur/konversi/pengaturan')
            if re.fullmatch(r'/pembelian/tagihan/simpan/baru/' + _UUID + r'(?:/pratinjau)?', path):
                candidates.insert(0, '/pembelian/tagihan/baru')
            candidates.extend((parent, route(path)[0]))
            safe_ref = next((p for p in candidates if is_get(p)), '')
        token = _request.set((scope.get('path', ''), scope.get('method', 'GET'), safe_ref))
        query_token = _header_query.set(scope.get('query_string', b'').decode('latin1'))
        try:
            await self.app(scope, receive, send)
        finally:
            _header_query.reset(query_token)
            _request.reset(token)

ROOTS = (
    ('/aset-tetap', 'Aset Tetap'), ('/pembelian-aset', 'Pembelian Aset'), ('/penawaran-aset', 'Penawaran Aset'),
    ('/biaya-dibayar-di-muka', 'Biaya Dibayar di Muka'),
    ('/manufaktur/konversi', 'Konversi Produk'),
    ('/persediaan/saldo-awal', 'Saldo Awal'),
    ('/persediaan/kartu-stok', 'Kartu Stok'),
    ('/persediaan/transfer', 'Transfer Gudang'),
    ('/persediaan/gudang', 'Gudang'),
    ('/persediaan/barang', 'Barang Persediaan'),
    ('/pembelian/tagihan', 'Tagihan Pembelian'),
    ('/pembelian/utang', 'Utang Pemasok'),
    ('/penjualan/penawaran', 'Penawaran'),
    ('/penjualan/pemesanan', 'Pemesanan'),
    ('/penjualan/pengiriman', 'Pengiriman'),
    ('/penjualan/barang', 'Faktur Barang'),
    ('/penjualan/piutang', 'Piutang Pelanggan'),
    ('/jurnal-umum/berulang', 'Transaksi Berulang'),
    ('/jurnal-manual', 'Jurnal Manual'),
    ('/jurnal-umum', 'Jurnal Umum'),
    ('/laporan/laba-rugi', 'Laba Rugi'),
    ('/buku-besar', 'Buku Besar'), ('/kas-bank/mutasi', 'Mutasi Kas & Bank'),
    ('/kas-bank/pembayaran-pemasok', 'Pembayaran Pemasok'), ('/kas-bank', 'Kas & Bank'),
    ('/biaya-terutang', 'Biaya Terutang Lama'),
    ('/biaya', 'Biaya'), ('/penjualan', 'Penjualan'),
    ('/manufaktur', 'Manufaktur'), ('/produk', 'Produk dan Satuan'),
    ('/kontak', 'Kontak'), ('/pajak', 'Katalog PPN'), ('/akun', 'Daftar Akun'),
    ('/draf', 'Draf Jurnal'), ('/pengaturan', 'Pengaturan'),
)
_UUID = r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}'

def route(path, title='Halaman'):
    """Return (root, crumbs). Identifiers stay in URLs, never become labels."""
    aliases = {'/persediaan': '/persediaan/gudang', '/kas-bank/biaya': '/biaya'}
    path = aliases.get(path, path)
    if path=='/laporan':return '/laporan',[('', 'Laporan')]
    report_labels={'/laporan/laba-rugi':'Laba Rugi','/laporan/neraca-saldo':'Neraca Saldo'}
    if path in report_labels:return path,[('/laporan','Laporan'),('',report_labels[path])]
    goods=re.fullmatch(r'/pembelian/dokumen/('+_UUID+r')(?:/(.*))?',path)
    if goods:
        detail='/pembelian/dokumen/'+goods[1];tail=goods[2]or''
        crumbs=[('/pembelian','Pembelian')]
        if not tail:return '/pembelian',[*crumbs,('','Detail dokumen')]
        current={'ubah':'Ubah dokumen','duplikat':'Duplikat dokumen','pesan':'Buat Pemesanan'}.get(tail,'Tindakan dokumen')
        return '/pembelian',[*crumbs,(detail,'Detail dokumen'),('',current)]
    if path=='/pembelian':return '/pembelian',[('','Pembelian')]
    if path=='/pembelian/baru':return '/pembelian',[('/pembelian','Pembelian'),('','Tambah dokumen')]
    purchase=re.fullmatch(r'/pembelian-aset/dokumen/('+_UUID+r')(?:/(.*))?',path)
    if purchase:
        detail='/pembelian-aset/dokumen/'+purchase[1];tail=purchase[2]or''
        crumbs=[('/pembelian-aset','Pembelian Aset')]
        if not tail:return '/pembelian-aset',[*crumbs,('','Detail Pembelian')]
        action=tail.rsplit('/',1)[-1]
        current={'ubah':'Ubah Dokumen','duplikat':'Duplikat Dokumen','pesan':'Buat Pemesanan','penerimaan':'Penerimaan',
         'dp':'Catat DP','akui':'Catat Tagihan','alokasi':'Alokasikan DP','bayar':'Catat Pembayaran','balik':'Balik Kejadian',
         'hapus':'Hapus Dokumen','setujui':'Setujui Penawaran','tolak':'Tolak Penawaran','batal':'Batalkan Dokumen'}.get(action,'Periksa Tindakan')
        return '/pembelian-aset',[*crumbs,(detail,'Detail Pembelian'),('',current)]
    asset=re.fullmatch(r'/aset-tetap/('+_UUID+r')/(akun|penyesuaian|penyusutan-buku|posting-buku|koreksi-buku)(?:/(.*))?',path)
    if asset:
        detail='/aset-tetap/'+asset[1];section=detail+'/'+asset[2]
        label={'akun':'Akun Aset','penyesuaian':'Penyesuaian','penyusutan-buku':'Penyusutan','posting-buku':'Riwayat Pembukuan','koreksi-buku':'Pembalik'}[asset[2]]
        # Kembali walks this chain: Pembalik, Riwayat Pembukuan, Penyusutan, asset.
        steps=[(detail+'/penyusutan-buku','Penyusutan'),(detail+'/posting-buku','Riwayat Pembukuan')][:{'posting-buku':1,'koreksi-buku':2}.get(asset[2],0)]
        crumbs=[('/aset-tetap','Aset Tetap'),(detail,'Detail Aset'),*steps]
        if not asset[3]:return '/aset-tetap',[*crumbs,('',label)]
        tail=asset[3];action=tail.rsplit('/',1)[-1]
        current='Hasil Penyimpanan'if tail.startswith('status/')else'Detail Jurnal'if tail.startswith('jurnal/')else{'mulai':'Aktifkan Penyusutan','hentikan':'Hentikan Penyusutan'}.get(action,'Tinjau Pembalik'if asset[2]=='koreksi-buku'else'Periksa Penyusutan')
        return '/aset-tetap',[*crumbs,(section,label),('',current)]
    asset_form=re.fullmatch(r'/(aset-tetap|pembelian-aset|penawaran-aset)/('+_UUID+r')/form/([^/]+)',path)
    if asset_form:
        root='/'+asset_form[1];detail=root+'/'+asset_form[2]
        label=dict(ROOTS)[root]
        current={'ubah_info':'Ubah Informasi','catat_tiba':'Catat Kedatangan','catat_siap':'Catat Kesiapan','dp':'Bayar DP','akui':'Akui Perolehan','alokasi':'Alokasi DP','bayar':'Bayar Tagihan','balik':'Koreksi Transaksi','terima':'Terima Penawaran','tolak':'Tolak Penawaran','pesan':'Buat Pembelian'}.get(asset_form[3],'Periksa Tindakan')
        return root,[(root,label),(detail,'Detail'),('',current)]
    asset_proof=re.fullmatch(r'/pembelian-aset/('+_UUID+r')/bukti(?:/(.*))?',path)
    if asset_proof:
        detail='/pembelian-aset/'+asset_proof[1];collection=detail+'/bukti';tail=asset_proof[2]or''
        crumbs=[('/pembelian-aset','Pembelian Aset'),(detail,'Detail Pembelian')]
        if not tail:return '/pembelian-aset',[*crumbs,('','Serah Terima')]
        current='Catat Serah Terima'if tail=='baru'else'Hasil Penyimpanan'if tail.startswith('status/')else'Detail Serah Terima'
        crumbs.append((collection,'Serah Terima'))
        doc=re.fullmatch('('+_UUID+r')/form/([^/]+)',tail)
        if doc:
            crumbs.append((collection+'/'+doc[1],'Detail Serah Terima'))
            current={'terima':'Terima','review':'Ubah Bukti Penguasaan','tolak':'Tolak','cabut':'Cabut'}.get(doc[2],'Periksa')+' Serah Terima'
        return '/pembelian-aset',[*crumbs,('',current)]
    asset_journal=re.fullmatch(r'/pembelian-aset/('+_UUID+r')/jurnal/('+_UUID+r')',path)
    if asset_journal:
        detail='/pembelian-aset/'+asset_journal[1]
        return '/pembelian-aset',[('/pembelian-aset','Pembelian Aset'),(detail,'Detail Pembelian'),('','Detail Jurnal')]
    if re.fullmatch('/pembelian/pembayaran/' + _UUID + '/hapus', path):
        return '/pembelian/tagihan', [('/pembelian/tagihan', 'Tagihan Pembelian'), ('', 'Hapus Pembayaran')]
    if re.fullmatch('/jurnal/' + _UUID, path):
        return '/jurnal-umum', [('/jurnal-umum', 'Jurnal Umum'), ('', 'Detail Jurnal')]
    matching=re.fullmatch(r'/kas-bank/([^/]+)/rekonsiliasi(?:/(?:bukti/('+_UUID+r')|pilihan|manual|periksa|cocok|batal))?',path)
    if matching:
        base='/kas-bank/'+matching[1]+'/rekonsiliasi'
        crumbs=[('/kas-bank','Kas & Bank')]
        if path==base:return '/kas-bank',[*crumbs,('','Rekonsiliasi Bank')]
        return '/kas-bank',[*crumbs,(base,'Rekonsiliasi Bank'),('','Rincian Bukti Bank'if matching[2]else'Periksa Rekonsiliasi')]
    dp=re.fullmatch(r'/penjualan/pemesanan/('+_UUID+r')/dp/(?:('+_UUID+r')(?:/(ubah|hapus|simpan)(?:/pratinjau)?)?|(baru)|status/('+_UUID+r'))',path)
    if dp:
        root='/penjualan/pemesanan';order=root+'/'+dp[1]
        crumbs=[(root,'Pemesanan'),(order,'Detail Pemesanan')]
        if dp[2]and dp[3]in('ubah','hapus'):crumbs.append((order+'/dp/'+dp[2],'Detail DP'))
        label='Hasil Penyimpanan DP'if dp[5]else'Terima DP'if dp[4]else{'ubah':'Ubah DP','hapus':'Hapus DP','simpan':'Periksa DP'}.get(dp[3],'Detail DP')
        return root,[*crumbs,('',label)]
    # Settlement pages are distinct documents, not tabs inside an invoice.
    sales = '/penjualan/barang'
    labels = {'penerimaan': 'Penerimaan Pembayaran', 'uang-muka': 'DP Pelanggan',
              'alokasi-dp': 'Alokasi DP', 'retur': 'Retur Barang', 'refund': 'Pengembalian Uang'}
    settlement = re.fullmatch(sales + r'/(penerimaan|uang-muka|alokasi-dp|retur|refund)/(' + _UUID + r')(?:/(ubah|hapus|simpan)(?:/pratinjau)?)?', path)
    if settlement:
        kind, ident, action = settlement.groups()
        root = '/penjualan/pemesanan' if kind == 'uang-muka' else sales
        crumbs = [(root, 'Pemesanan' if kind == 'uang-muka' else 'Faktur Barang')]
        label = labels[kind]
        if action in ('ubah', 'hapus'):
            crumbs.append((sales + '/' + kind + '/' + ident, 'Detail ' + label))
        current = {'ubah': 'Ubah ', 'hapus': 'Hapus ', 'simpan': 'Periksa '}.get(action, 'Detail ') + label
        return root, [*crumbs, ('', current)]
    creation = re.fullmatch(sales + r'/(' + _UUID + r')/(penerimaan|alokasi-dp|retur)/(?:baru|' + _UUID + r'/simpan(?:/pratinjau)?)', path)
    if creation:
        ident, kind = creation.groups()
        label = {'penerimaan': 'Terima Pembayaran', 'alokasi-dp': 'Perhitungkan DP', 'retur': 'Retur Barang'}[kind]
        return sales, [(sales, 'Faktur Barang'), (sales + '/' + ident, 'Detail Faktur Barang'), ('', label)]
    refund = re.fullmatch(sales + r'/(retur|dana)/(' + _UUID + r')/refund/(?:baru|' + _UUID + r'/simpan(?:/pratinjau)?)', path)
    if refund:
        crumbs = [(sales, 'Faktur Barang')]
        if refund[1] == 'retur':
            crumbs.append((sales + '/retur/' + refund[2], 'Detail Retur Barang'))
        return sales, [*crumbs, ('', 'Kembalikan Uang')]
    settlement_status = re.fullmatch(sales + r'/(penerimaan|uang-muka|alokasi-dp|retur|refund)/status/' + _UUID, path)
    if settlement_status:
        return sales, [(sales, 'Faktur Barang'), ('', 'Hasil Penyimpanan ' + labels[settlement_status[1]])]
    # Recurring expenses are a distinct collection inside the Biaya module.
    recurring='/biaya/berulang'
    if path==recurring or path.startswith(recurring+'/'):
        module='/biaya';ancestors=[(module,'Biaya')]
        if path==recurring:return module,[*ancestors,('','Biaya Berulang')]
        collection=[*ancestors,(recurring,'Biaya Berulang')]
        if path==recurring+'/baru':return module,[*collection,('','Tambah')]
        schedule=re.fullmatch(recurring+r'/('+_UUID+r')(?:/(ubah|pratinjau)|/tindakan/(jeda|aktifkan|hapus))?',path)
        if schedule:
            ident,action,kind=schedule.groups()
            detail=recurring+'/'+ident
            if not action and not kind:
                current=('Tambah'if title.lower().startswith('tambah')else
                         'Detail'if title=='Halaman'or title.lower().startswith('detail')else'Formulir')
                return module,[*collection,('',current)]
            current={'jeda':'Jeda jadwal','aktifkan':'Lanjutkan jadwal','hapus':'Hapus jadwal'}.get(kind)
            current=current or{'ubah':'Ubah','pratinjau':'Periksa jadwal'}[action]
            return module,[*collection,(detail,'Detail'),('',current)]
        # Never fabricate a document/action ancestor for malformed paths.
        return module,[*collection,('','Halaman tidak dikenal')]
    for root, label in ROOTS:
        if path == root:
            return root, [('', label)]
        if not path.startswith(root + '/'):
            continue
        rest = path[len(root) + 1:]
        parts = rest.split('/')
        # Biaya's document collection is a URL detail, not an extra workflow step.
        if root == '/biaya' and parts[0] == 'dokumen':
            parts = parts[1:]
        action = parts[-1] if parts else ''
        names = {'baru': 'Tambah', 'ubah': 'Ubah', 'koreksi': 'Koreksi',
                 'hapus': 'Hapus', 'duplikat': 'Duplikat', 'bayar': 'Catat Pembayaran',
                 'posting': 'Tinjau', 'grup': 'Grup Kontak', 'satuan': 'Satuan',
                 'impor': 'Impor', 'laporan': 'Laporan', 'pengaturan': 'Pengaturan',
                 'sumber': 'Sumber Biaya', 'riwayat-dihapus': 'Riwayat Dihapus',
                 'riwayat': 'Riwayat Penghapusan', 'penanggung-jawab': 'Alihkan Penanggung Jawab'}
        current = names.get(action, 'Detail')
        if root == '/manufaktur' and len(parts) == 3 and parts[1] == 'versi' and re.fullmatch(_UUID, parts[0]):
            return root, [(root, label), (root + '/' + parts[0], 'Detail'), ('', 'Versi Formula')]
        if 'penerimaan' in parts and action == 'koreksi': current = 'Koreksi Penerimaan'
        if root == '/biaya' and current == 'Detail' and title.lower().startswith('tambah'): current = 'Tambah'
        if any(s in parts for s in ('status', 'hasil')):
            current = 'Hasil Penyimpanan'
        crumbs = [(root, label)]
        # Only actual document GET routes are parents of their editor/confirmation.
        match = re.match(r'^(' + _UUID + r')(?:/|$)', '/'.join(parts))
        if match and action in ('ubah', 'koreksi', 'hapus', 'duplikat', 'bayar', 'posting', 'sumber', 'riwayat', 'penanggung-jawab'):
            prefix = root + ('/dokumen' if root == '/biaya' else '')
            crumbs.append((prefix + '/' + match[1], 'Detail'))
        crumbs.append(('', current))
        return root, crumbs
    return '', [('', title)]

def logical_path():
    path, method, referer = _request.get()
    if method != 'GET' and referer and route(path)[0] and route(path)[0] == route(referer)[0]:
        return referer
    return path

def _purchase_crumbs(path, crumbs, query):
    """Presentation-only category ancestry; URLs and business routes stay intact."""
    try:
        values = dict(parse_qsl(query, keep_blank_values=True, max_num_fields=64))
    except ValueError:
        values = {}
    tab = values.get('tab', '')
    root = [('/pembelian', 'Pembelian')]
    if path == '/pembelian':
        # The unqualified URL only opens the first category tab.
        if tab not in ('penawaran', 'pemesanan'):
            return crumbs, False
        return [*root, ('', 'Persediaan')], True
    if path == '/pembelian-aset':
        return [*root, ('', 'Aset Tetap')], True
    if path.startswith('/pembelian/dokumen/') or path == '/pembelian/baru':
        if crumbs and crumbs[0][0] == '/pembelian':
            stage = 'pemesanan' if tab == 'pemesanan' or values.get('jenis') == 'pesanan' else 'penawaran'
            return [*root, ('/pembelian?tab=' + stage, 'Persediaan'), *crumbs[1:]], False
    if path.startswith('/pembelian-aset/') and crumbs and crumbs[0][0] == '/pembelian-aset':
        # A document opens on Tagihan unless its own stage is named.
        stage = tab if tab in ('penawaran', 'pemesanan', 'penerimaan', 'tagihan') else 'tagihan' if re.fullmatch('/pembelian-aset/dokumen/' + _UUID, path) else 'penawaran'
        rest = [(href + '?tab=' + tab if stage == tab and re.fullmatch('/pembelian-aset/dokumen/' + _UUID, href) else href, label) for href, label in crumbs[1:]]
        return [*root, ('/pembelian-aset?tab=' + stage, 'Aset Tetap'), *rest], False
    return crumbs, False

# A page opened from a tab row has no Back button; only pages below it do.
TAB_LISTS = ('/kas-bank/mutasi', '/kas-bank/pembayaran-pemasok', '/biaya/berulang', '/biaya-dibayar-di-muka', '/manufaktur/konversi')

def _section_crumbs(path, crumbs):
    """Tabs keep their own routes but sit inside the menu entry that opens them."""
    for root, parent in (('/kas-bank/mutasi', ('/kas-bank', 'Kas & Bank')),
                         ('/kas-bank/pembayaran-pemasok', ('/kas-bank', 'Kas & Bank')),
                         ('/biaya-dibayar-di-muka', ('/biaya', 'Biaya')),
                         ('/manufaktur/konversi', ('/manufaktur', 'Manufaktur'))):
        if path == root or path.startswith(root + '/'):
            return [parent, *crumbs]
    return crumbs

def manufacturing_sections(conversion):
    """Server-rendered tabs for destinations the caller has already allowed."""
    path = logical_path()
    if not conversion or not (path == '/manufaktur' or path.startswith('/manufaktur/')):
        return ''
    base = '/manufaktur/konversi'
    current = base if path == base or path.startswith(base + '/') else '/manufaktur'
    return '<nav class="manufacturing-sections" aria-label="Bagian Manufaktur">' + ''.join(
        '<a href="' + href + '"' + (' aria-current="page"' if href == current else '') + '>' + label + '</a>'
        for href, label in (('/manufaktur', 'Produk &amp; Formula'), (base, 'Konversi Produk'))) + '</nav>'

def purchase_sections():
    """Category tabs for Pembelian; only destinations whose own gates are open."""
    path = logical_path()
    asset = any(path == root or path.startswith(root + '/') for root in ('/pembelian-aset', '/penawaran-aset'))
    if path == '/pembelian/utang' or not (asset or path == '/pembelian' or path.startswith('/pembelian/')):
        return ''  # General reports belong to the Laporan catalogue.
    from .purchase_entry221 import options
    rows = options()
    if len(rows) < 2:
        return ''
    current = 'fixed_asset' if asset or '/baru/asset_receipt/' in path else 'inventory'
    return '<nav class="manufacturing-sections purchase-sections" aria-label="Jenis Pembelian">' + ''.join(
        '<a href="' + escape(row['href'], quote=True) + '"' + (' aria-current="page"' if row['id'] == current else '') + '>' + escape(row['label']) + '</a>'
        for row in rows) + '</nav>'

def page_header(title):
    path, method, referer = _request.get()
    if method != 'GET' and referer:
        # Validation responses retain their original GET location, not a POST action.
        base, _ = route(path)
        ref_base, _ = route(referer)
        if base and base == ref_base:
            path = referer
    root, crumbs = route(path, title)
    crumbs, category_index = _purchase_crumbs(path, crumbs, _header_query.get())
    crumbs = _section_crumbs(path, crumbs)
    purchase = len(crumbs) > 1 and crumbs[0] == ('/pembelian', 'Pembelian') and crumbs[1][1] in ('Persediaan', 'Aset Tetap')
    parent = next((href for href, _ in reversed(crumbs) if href), '')
    items = []
    # On phones a deep depreciation trail keeps its two nearest steps readable.
    far = len(crumbs) - 2 if len(crumbs) > 3 and re.fullmatch(r'/aset-tetap/' + _UUID + r'/(?:penyusutan|posting|koreksi)-buku(?:/.*)?', path) else 0
    for index, (href, label) in enumerate(crumbs):
        category = (' data-purchase-chooser' if label == 'Pembelian' else ' data-purchase-inventory' if label == 'Persediaan' else '') if purchase else ''
        items.append(('<li class="crumb-far">' if index < far else '<li>') + ('<a href="' + escape(href, quote=True) + '"' + category + '>' + escape(label) + '</a>' if href and (href != parent or purchase and not category_index) else '<span' + (' aria-current="page"' if not href else '') + '>' + escape(label) + '</span>') + '</li>')
    back = '<a id="page-back" class="page-back" data-nav-back href="' + escape(parent or root or '#main-content', quote=True) + '" aria-label="Kembali"' + (' data-purchase-category-back' if category_index else '') + ('' if parent and not category_index and path not in TAB_LISTS else ' hidden') + '>' + icon('back') + '<span class="page-back-label">Kembali</span></a>'
    return '<div class="page-location" data-navigation-path="' + escape(logical_path(), quote=True) + '"><nav aria-label="Breadcrumb"><ol id="page-breadcrumb">' + ''.join(items) + '</ol></nav><div class="page-heading-row"><h1 class="page-route-label">' + escape(title) + '</h1>' + back + '</div></div><p id="navigation-pending" class="navigation-pending" role="alert" hidden></p>'

_ICONS = {
    'biaya': '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h4"/>',
    'jual': '<path d="M5 8h14l1 13H4zM9 8V6a3 3 0 0 1 6 0v2"/><path d="m9 14 3-3 3 3M12 11v6"/>',
    'beli': '<path d="M3 3h2l3 12h10l3-9H6"/><circle cx="9" cy="20" r="1"/><circle cx="18" cy="20" r="1"/>',
    'kas': '<rect x="3" y="5" width="18" height="15" rx="3"/><path d="M3 9h18M16 13h5"/><circle cx="16" cy="15" r=".5"/>',
    'company': '<path d="M4 21V5l8-2v18M12 9h8v12M2 21h20M7 7h2M7 11h2M7 15h2M15 12h2M15 16h2"/>',
    'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2"/>',
    'moon': '<path d="M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z"/>',
    'sun': '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5"/>',
    'menu': '<path d="M4 6h16M4 12h16M4 18h16"/>',
    'back': '<path d="m10 5-7 7 7 7M3 12h18"/>',
    'chevron': '<path d="m6 9 6 6 6-6"/>',
}

def icon(name):
    return '<svg class="ui-icon ui-icon-' + name + '" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + _ICONS[name] + '</svg>'

def toolbar(company, email, switch, quick):
    actions = ''
    for label, href in quick:
        if isinstance(href, tuple):
            actions += '<details class="sales-quick"><summary>' + icon('jual') + 'Jual ' + icon('chevron') + '</summary><div class="sales-options">' + ''.join('<a href="' + escape(url, quote=True) + '">' + escape(name) + '</a>' for name, url in href) + '</div></details>'
        else:
            actions += '<a href="' + escape(href, quote=True) + '">' + icon({'Biaya':'biaya','Jual':'jual','Beli':'beli','Kas & Bank':'kas'}[label]) + escape(label) + '</a>'
    quick_html = '<details class="quick-menu" id="quick-menu" open><summary>Transaksi ' + icon('chevron') + '</summary><nav aria-label="Transaksi cepat">' + actions + '</nav></details>' if quick else ''
    return ('<header class="topbar" id="app-toolbar"><button type="button" class="menu-toggle" id="menu-toggle" aria-haspopup="dialog" aria-controls="navigation-dialog" aria-expanded="false" hidden>' + icon('menu') + 'Menu</button>'
        + quick_html + '<div class="toolbar-settings"><span class="company" title="' + escape(company, quote=True) + '">' + icon('company') + '<span>' + escape(company) + '</span></span><span class="header-language" aria-label="Bahasa Indonesia" title="Bahasa Indonesia">ID</span>'
        + '<button type="button" id="theme-toggle" class="toolbar-button" role="switch" aria-checked="false" aria-label="Mode gelap">' + icon('moon') + icon('sun') + '<span class="theme-label">Gelap</span></button>'
        + '<details class="account-menu"><summary aria-label="Menu akun"><span class="avatar" aria-hidden="true">' + icon('user') + '</span><span class="account-label">Akun</span>' + icon('chevron') + '</summary><div class="account-popover"><p class="mobile-language">Bahasa Indonesia</p><p class="account-email">' + escape(email or 'Akun aktif') + '</p><p class="account-company">' + escape(company) + '</p>' + switch + '<a href="/keluar">Keluar</a></div></details></div></header>')

THEME_BOOT = '''<script>try{document.documentElement.dataset.theme=localStorage.getItem('lajur.theme.v1')==='dark'?'dark':'light'}catch(e){document.documentElement.dataset.theme='light'}</script>'''
STYLE = '''<style>
:root{--surface:#fff;--canvas:#f5f7f4;--ink:#1b3027;--muted:#53665b;--line:#d4dfd7;--soft:#edf3ee;--link:#245f47;--focus:#28754e;--primary:#1d5947;--on-primary:#fff;--alert:#79311c;--alert-bg:#fff1e8}
html[data-theme=dark]{color-scheme:dark;--surface:#192b25;--canvas:#101d18;--ink:#edf5ef;--muted:#bacbc0;--line:#5c7468;--soft:#253e32;--link:#a2dfbb;--focus:#b4e8c7;--primary:#a4dabb;--on-primary:#102b1c;--alert:#ffd3ae;--alert-bg:#422e21}
html body{background:var(--canvas);color:var(--ink)}
#app-toolbar{position:relative;z-index:25;min-height:80px;padding:16px 32px;gap:16px;background:var(--surface);border-color:var(--line);flex-wrap:nowrap}
#app-toolbar a,#app-toolbar summary,#app-toolbar button{min-height:44px;font-size:14px;line-height:1.4}
#app-toolbar a{display:inline-flex;align-items:center;gap:7px;padding:10px 12px;border-radius:9px;text-decoration:none;color:var(--link);font-weight:650}
#app-toolbar a:hover{background:var(--soft)}
.ui-icon{flex:none;vertical-align:middle}.ui-icon-sun{display:none}html[data-theme=dark] .ui-icon-sun{display:block}html[data-theme=dark] .ui-icon-moon{display:none}
.toolbar-settings{margin-left:auto;display:flex;gap:10px;align-items:center;min-width:0}
#app-toolbar .company{display:flex;align-items:center;gap:8px;color:var(--ink);font-size:14px;max-width:240px;overflow-wrap:anywhere}
.header-language{color:var(--muted);font-size:12px;font-weight:750;padding:8px}
#app-toolbar .toolbar-button{display:inline-flex;align-items:center;gap:7px;background:var(--soft);color:var(--ink);border:1px solid var(--line);padding:9px 12px}
#app-toolbar details{position:relative;min-width:0}
#app-toolbar summary{display:flex;align-items:center;gap:8px;padding:8px 10px;border:1px solid var(--line);border-radius:9px;cursor:pointer;color:var(--ink);list-style:none;font-weight:650}
#app-toolbar summary::-webkit-details-marker{display:none}
#app-toolbar .quick-menu>summary{display:none}
#app-toolbar .quick-menu>nav{display:flex;align-items:center;gap:2px}
#app-toolbar .quick-menu a{white-space:nowrap}
#app-toolbar :focus-visible,.page-location :focus-visible{outline:3px solid var(--focus);outline-offset:3px}
.avatar{display:grid;place-items:center;width:27px;height:27px;border-radius:50%;background:var(--soft);color:var(--link);font-size:13px}
.sales-options{position:absolute;top:calc(100% + 8px);left:0;min-width:170px;padding:8px;background:var(--surface);border:1px solid var(--line);border-radius:10px;box-shadow:0 12px 32px #0002;z-index:45}.sales-options a{width:100%}
.account-popover{position:absolute;right:0;top:calc(100% + 8px);width:280px;max-width:calc(100vw - 36px);padding:16px;background:var(--surface);border:1px solid var(--line);border-radius:12px;box-shadow:0 12px 32px #0002;z-index:40}
.mobile-language{display:none}
.account-popover p{margin:0 0 8px;overflow-wrap:anywhere}.account-email{font-weight:700;color:var(--ink)}.account-company{color:var(--muted);font-size:13px}.account-popover a{width:100%}
.page-location{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 16px;min-width:0;min-height:44px}.page-location nav{flex:1}.page-heading-row{flex:none}@media screen{.page-heading-row>.page-route-label{position:absolute;width:1px;height:1px;min-height:0;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}}
.page-location nav{min-width:0;margin-bottom:0}.page-heading-row{display:flex;align-items:flex-start;gap:16px;min-width:0}.page-heading-row>h1{min-width:0;flex:1;min-height:44px;display:flex;align-items:center;margin:0;overflow-wrap:anywhere}#page-breadcrumb{display:flex;gap:8px;align-items:center;flex-wrap:wrap;list-style:none;padding:0;margin:0;font-size:13px;line-height:20px;color:var(--muted)}
#page-breadcrumb li{display:flex;align-items:center;gap:8px;min-height:28px;overflow-wrap:anywhere}#page-breadcrumb li+li:before{content:'›';color:var(--muted)}
#page-breadcrumb [aria-current]{color:var(--ink);font-weight:650}#page-breadcrumb a{padding:4px 0;color:var(--link);text-underline-offset:3px}
main .page-back{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:9px 13px;background:var(--surface);color:var(--link);border:1px solid var(--line);border-radius:9px;font-weight:650;text-decoration:none;flex:none}
main .page-back[hidden],.navigation-pending[hidden]{display:none}.navigation-pending{border:1px solid var(--alert);border-radius:10px;background:var(--alert-bg);color:var(--alert);padding:14px;scroll-margin-top:100px}
/* Shared presentation for existing page sections and in-page tabs. */
#main-content :is(.nav-tabs,.biaya-module-nav,.manufacturing-sections){display:flex;flex-wrap:wrap;gap:4px;border:0;border-bottom:1px solid var(--line);margin:12px 0 22px;padding:0;overflow:visible}
#main-content :is(.nav-tabs .nav-link,.biaya-module-nav a,.manufacturing-sections a){display:inline-flex;align-items:center;min-height:44px;padding:9px 12px;box-sizing:border-box;line-height:1.4;white-space:normal;overflow-wrap:anywhere;border:0;border-bottom:2px solid transparent;border-radius:0;background:transparent;color:var(--link);text-decoration:none}
#main-content :is(.nav-tabs .nav-link.active,.nav-tabs [aria-selected=true],.biaya-module-nav [aria-current=page],.manufacturing-sections [aria-current=page]){border-bottom-color:var(--link);font-weight:700;color:var(--ink);background:transparent;box-shadow:none}
#main-content :is(.nav-tabs .nav-link,.biaya-module-nav a,.manufacturing-sections a):focus-visible{outline:3px solid var(--focus);outline-offset:-3px}
#main-content .purchase-sections{margin-bottom:0}
html[data-theme=dark] main{color:var(--ink)}
html[data-theme=dark] main :is(h1,h2,h3,h4,label,legend,strong,th,td){color:var(--ink)}
html[data-theme=dark] main :is(.subtitle,.muted,.empty,.table-hint,.hint,.help,.note,.lr-note,.lr-summary dt,.lr-code,caption,small,.list-paging [aria-disabled=true]){color:var(--muted)!important}
html[data-theme=dark] main :is(.panel,section,fieldset,article,details,.notice,.summary,.item,.row,.card,.edit-notice,.formula-summary,.recovery-summary,.mfg-intro,.mfg-row,.mfg-plan,.mfg-reference,.mfg-readonly-values,.journal-line,.journal-impact,.journal-status,.ledger-inline,.ap .status,.invoice-review,.receipt-impact,.invoice-delete-removed,.goods-sale .impact,.badge-status,.payment-summary .remaining,.delete-impact>div,.delete-cash,.lr-status,[style*="background"]){background:var(--surface)!important;color:var(--ink)!important;border-color:var(--line)!important}
html[data-theme=dark] main :is(th,td,table,hr){border-color:var(--line)!important}
html[data-theme=dark] main :is(input:not([type=hidden]),select,textarea){background:var(--canvas)!important;color:var(--ink)!important;border-color:var(--line)!important}
html[data-theme=dark] main :is(input,textarea)::placeholder{color:var(--muted)}
html[data-theme=dark] main a{color:var(--link)!important}
html[data-theme=dark] main :is(button,.action){background:var(--primary)!important;color:var(--on-primary)!important;border-color:var(--line)!important}
html[data-theme=dark] main :is(button.secondary,.secondary,.cancel,.page-back){background:var(--surface)!important;color:var(--link)!important;border:1px solid var(--line)!important}
html[data-theme=dark] main :is(.error,.warning,.alert,.mfg-warning,.journal-error,.ledger-error,[role=alert]){background:var(--alert-bg)!important;color:var(--alert)!important;border-color:var(--alert)!important}
html[data-theme=dark] main :is(.flag,.badge,.tag){background:var(--soft)!important;color:var(--ink)!important}
html[data-theme=dark] main [style*="color:"]:not(button):not(.action){color:var(--ink)!important}
html[data-theme=dark] main :is(button.danger,button.delete,.danger button,button[style*="background:#a"],button[style*="background:#9"]){background:#f8b4a4!important;color:#39170e!important}
html[data-theme=dark] main .page-sections{border-color:var(--line)!important}html[data-theme=dark] main .page-sections-title{color:var(--muted)!important}html[data-theme=dark] main .page-sections [aria-current=page]{color:var(--ink)!important}
html[data-theme=dark] main summary{color:var(--ink)}
html[data-theme=dark] main :focus-visible{outline-color:var(--focus)!important}
@media(min-width:761px){main .page-back{order:1;margin-left:auto}}
@media(max-width:1100px){#app-toolbar .quick-menu>nav{flex-direction:column;align-items:stretch}#app-toolbar .sales-options{position:static;box-shadow:none;margin-top:6px}#app-toolbar .sales-quick{width:100%}#app-toolbar .quick-menu>summary{display:flex}#app-toolbar .quick-menu:not([open])>nav{display:none}#app-toolbar .quick-menu>nav{position:absolute;top:calc(100% + 8px);left:0;width:290px;display:flex;flex-wrap:wrap;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--surface);box-shadow:0 12px 32px #0002}#app-toolbar{gap:10px;padding:16px 22px}.toolbar-settings{gap:5px}#app-toolbar .company{max-width:160px}.theme-label,.account-label{display:none}}
@media(max-width:760px){
 #app-toolbar{position:sticky;top:0;display:grid;grid-template-columns:auto minmax(0,1fr) auto auto;gap:10px;padding:12px 18px}
 #app-toolbar .menu-toggle{padding:10px 12px;font-size:14px}
 .toolbar-settings{display:contents}#app-toolbar .menu-toggle{grid-row:1;grid-column:1}#app-toolbar .company{grid-row:1;grid-column:2;max-width:none;flex:1;font-size:13px;line-height:1.4}
 #app-toolbar .account-menu{grid-row:1;grid-column:4}#app-toolbar .account-label{display:inline}#app-toolbar .account-menu summary{padding:8px}#app-toolbar .account-menu .avatar{display:none}
 #app-toolbar .quick-menu{display:none!important}#app-toolbar .quick-menu>summary{display:flex;justify-content:space-between}
 #app-toolbar .quick-menu:not([open])>nav{display:none}#app-toolbar .quick-menu>nav{position:absolute;top:calc(100% + 8px);left:0;width:240px;max-width:calc(100vw - 36px);display:grid;grid-template-columns:1fr 1fr;gap:5px;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--surface);box-shadow:0 12px 32px #0002}
 #app-toolbar .header-language{display:none}#app-toolbar #theme-toggle{grid-row:1;grid-column:3;min-width:44px;justify-content:center;padding:9px}#app-toolbar .theme-label{display:none}.mobile-language{display:block;color:var(--muted);font-size:12px}
 .page-location nav{display:block}#page-breadcrumb{font-size:12px;gap:5px}#page-breadcrumb a{min-height:44px;line-height:44px;padding:0}
 /* Long trails shorten their ancestors instead of adding a second row. */
 .page-location nav{overflow:hidden}#page-breadcrumb{flex-wrap:nowrap}#page-breadcrumb li{min-width:0;flex:0 20 auto;gap:5px}#page-breadcrumb li:last-child{flex-shrink:1}
 #page-breadcrumb .crumb-far{display:none}#page-breadcrumb .crumb-far+li:not(.crumb-far):before{content:none}
 #page-breadcrumb li>*{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#page-breadcrumb a:focus-visible{outline-offset:-3px}
 .page-location{margin-bottom:7px}.page-heading-row{gap:10px}main .page-back{width:auto;min-width:44px;justify-content:center;padding:9px 10px;gap:6px}.page-back-label{display:inline}
}
</style>'''

SCRIPT = r'''<script>(()=>{
 const main=document.getElementById('main-content'),bar=document.getElementById('app-toolbar');if(!main||!bar)return;
 const dark=document.getElementById('theme-toggle');
 function theme(value){document.documentElement.dataset.theme=value;dark.setAttribute('aria-checked',String(value==='dark'));dark.querySelector('.theme-label').textContent=value==='dark'?'Terang':'Gelap';}
 theme(document.documentElement.dataset.theme==='dark'?'dark':'light');dark.addEventListener('click',()=>{const value=dark.getAttribute('aria-checked')==='true'?'light':'dark';theme(value);try{localStorage.setItem('lajur.theme.v1',value)}catch(e){}});
 addEventListener('storage',e=>{if(e.key==='lajur.theme.v1')theme(e.newValue==='dark'?'dark':'light')});
 const menus=[...bar.querySelectorAll('details')],quick=document.getElementById('quick-menu'),narrow=matchMedia('(max-width:1100px)');
 function layout(){if(quick)quick.open=!narrow.matches}layout();narrow.addEventListener('change',layout);
 for(const d of menus){d.addEventListener('toggle',()=>{if(!d.open){for(const child of d.querySelectorAll('details[open]'))child.open=false;}if(d.open)for(const other of menus)if(other!==d&&!other.contains(d)&&(other!==quick||narrow.matches))other.open=false;});}
 document.addEventListener('click',e=>{for(const d of menus)if(!d.contains(e.target)&&(d!==quick||narrow.matches))d.open=false;});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'){const opened=menus.filter(d=>d.open&&(d!==quick||narrow.matches)&&d.getClientRects().length);const open=opened.find(d=>!opened.some(other=>other!==d&&d.contains(other)));if(open){e.preventDefault();open.open=false;open.querySelector('summary').focus({preventScroll:true});}}});
 const roots=['/pengaturan','/aset-tetap','/pembelian-aset','/penawaran-aset','/biaya-dibayar-di-muka','/jurnal-umum','/jurnal-manual','/draf','/jurnal','/akun','/buku-besar','/kas-bank','/kontak','/produk','/pajak','/manufaktur','/persediaan','/pembelian','/penjualan','/biaya','/biaya-terutang','/laporan/laba-rugi','/laporan/neraca-saldo'];
 const contextId='[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',contextUUID=new RegExp('^'+contextId+'$');
 const reversalContext=new RegExp('^/pembelian-aset/(?:'+contextId+'/form/balik|dokumen/'+contextId+'/keuangan/balik)$');
 function safe(value){try{const u=new URL(value,location.origin);if(u.origin!==location.origin||u.username||u.password||/%2f|%5c|\\|[\x00-\x1f]/i.test(u.pathname)||!(u.pathname==='/laporan'||roots.some(r=>u.pathname===r||u.pathname.startsWith(r+'/')))||/\/(?:api|cari|pratinjau|export|ekspor|unduh)(?:\/|$)/.test(u.pathname))return null;
  const out=new URL(u.pathname,location.origin);for(const[k,v]of u.searchParams){if(k==='company'&&v!==main.dataset.company)return null;
   if(u.pathname==='/laporan'&&(!['q','kategori','company'].includes(k)||k==='kategori'&&!['Semua','Keuangan','Akuntansi','Kas & Bank','Penjualan','Pembelian','Biaya','Persediaan'].includes(v)||k==='q'&&(v.length>160||/[\x00-\x1f\x7f-\x9f]/.test(v))))return null;
   const context=u.pathname==='/laporan'&&k==='kategori'||u.pathname==='/persediaan/kartu-stok'&&(k==='barang'&&contextUUID.test(v)||['qg','qb'].includes(k)&&v.length<=160&&!/[\x00-\x1f\x7f]/.test(v))||k==='asal'&&reversalContext.test(u.pathname)&&contextUUID.test(v)||u.pathname==='/laporan/neraca-saldo'&&k==='nol'&&['','1'].includes(v);
   if((context||/^(?:page|per_page|tab|q|cari|status|sisi|akun|dari|sampai|tanggal|tanggal_awal|tanggal_akhir|mulai|awal|akhir|gudang|produk|kontak|penerima|urut|jenis|tipe|mode|tampilan|grup|aktif|baru|company|halaman|baris|baris_per_page|rincian|kosong)$/.test(k)||/^[a-z_]{1,30}_page$/.test(k))&&v.length<=200)out.searchParams.append(k,v)}return out.pathname+out.search;
 }catch(e){return null}}
 const key='lajur.navigation.v1:'+main.dataset.actor+':'+main.dataset.company,now=()=>Date.now(),ttl=30*60*1000;
 function fresh(at,age=ttl){return typeof at==='number'&&Number.isFinite(at)&&at>now()-age;}
 function entryURL(entry){return entry&&fresh(entry.at)&&typeof entry.url==='string'?safe(entry.url):null;}
 let state={links:{},restore:null};
 try{const raw=JSON.parse(sessionStorage.getItem(key)||'null');if(raw&&fresh(raw.at)&&raw.links&&typeof raw.links==='object')state=raw}catch(e){}
 function save(){try{state.at=now();const entries=Object.entries(state.links).filter(([p,v])=>safe(p)&&entryURL(v)).sort((a,b)=>b[1].at-a[1].at).slice(0,40);state.links=Object.fromEntries(entries);if(state.restore&&!entryURL(state.restore))state.restore=null;sessionStorage.setItem(key,JSON.stringify(state));}catch(e){}}
 const current=document.querySelector('.page-location')?.dataset.navigationPath||location.pathname;
 if(state.arrival&&fresh(state.arrival.at,60000)&&entryURL(state.arrival.entry)&&state.arrival.requested==='/biaya/dokumen/baru'&&/^\/biaya\/dokumen\/[0-9a-f-]{36}$/.test(current)&&new URLSearchParams(location.search).get('baru')==='1'){state.links[current]=state.arrival.entry;state.arrival=null;save();}
 const back=document.getElementById('page-back'),fallback=back?.getAttribute('href'),initiallyHidden=back?.hidden,categoryBack=back?.hasAttribute('data-purchase-category-back');
 function resolvedParent(){
  if(!new RegExp('^/pembelian/pembayaran/'+contextId+'/hapus$').test(current))return null;
  const value=main.querySelector('[data-navigation-parent]')?.getAttribute('data-navigation-parent'),target=value&&safe(value);
  return target&&new RegExp('^/pembelian/(?:tagihan/|penyelesaian/dokumen/|pembayaran/tagihan/)'+contextId+'$').test(new URL(target,location.origin).pathname)?target:null;
 }
 function backPresentation(target,parent){const catalog=!!target&&new URL(target,location.origin).pathname==='/laporan';if(initiallyHidden&&!parent&&!catalog)return{href:fallback,hidden:true,catalog:false};
  // A remembered list of the other stage never replaces this page's own list.
  if(target&&fallback){const a=new URL(target,location.origin),b=new URL(fallback,location.origin);if(a.pathname===b.pathname&&!a.pathname.includes('/dokumen/')&&b.searchParams.has('tab')&&a.searchParams.get('tab')!==b.searchParams.get('tab'))target=null;}
  return target&&new URL(target,location.origin).pathname!==current?{href:target,hidden:false,catalog}:{href:parent||fallback,hidden:parent?false:initiallyHidden,catalog:false};}
 function applyBack(){if(!back)return;if(categoryBack){back.href=fallback;return;}const plan=backPresentation(entryURL(state.links[current]),resolvedParent());back.href=plan.href;back.hidden=plan.hidden;
  if(!plan.hidden)for(const cancel of main.querySelectorAll('a[data-nav-cancel]'))if(cancel.href!==back.href)cancel.href=back.href;
  const crumbs=document.getElementById('page-breadcrumb'),marker=crumbs?.querySelector('[data-catalog-parent]');
  if(plan.catalog&&initiallyHidden&&!marker&&crumbs){const li=document.createElement('li'),label=document.createElement('span');li.dataset.catalogParent='1';label.textContent='Laporan';li.append(label);crumbs.prepend(li);}else if(!plan.catalog&&marker)marker.remove();
 }if(back){applyBack();new MutationObserver(()=>applyBack()).observe(main,{childList:true,subtree:true});}
 const pending=()=>[...main.querySelectorAll('form')].some(f=>f.dataset.headerSubmitted==='1'||f.dataset.uncertain==='1'||f.dataset.sent==='1'||f.querySelector('[data-engine-transport],[data-engine-submitted-status]'));
 function checkLink(){return main.querySelector('[data-journal-transport-check] a[href], [data-engine-recovery] a[href]')}
 function warn(){if(document.getElementById('navigation-dialog')?.open)document.getElementById('menu-close')?.click();const alert=document.getElementById('navigation-pending');alert.replaceChildren(document.createTextNode('Simpan sedang diproses atau hasilnya belum diketahui. Periksa hasil sebelum meninggalkan halaman; kembali tidak membatalkan transaksi. '));const check=checkLink();if(check&&safe(check.href)){const link=check.cloneNode(true);link.textContent='Periksa hasil';link.dataset.navOutcome='1';alert.append(link);}alert.hidden=false;alert.tabIndex=-1;alert.focus();}
 document.addEventListener('submit',e=>{const f=e.target;
  // A copy is redrawn as a new form; keep the document it was copied from.
  const copy=/^(\/pembelian(?:-aset)?)\/dokumen\/[0-9a-f-]{36}\/duplikat$/.exec(current);
  if(back&&copy&&main.contains(f)){const url=safe(back.href);if(url){state.links[copy[1]+'/baru']={url,y:0,anchor:'',at:now()};save();}}
  if(e.defaultPrevented||f.method.toLowerCase()!=='post'||!main.contains(f))return;const action=e.submitter?.value||'';if(['lihat','cari','tambah','hitung','pratinjau','hapus_item','periksa'].includes(action)||/^(salin|hapus|hapusbaris):[0-9]{1,2}$/.test(action))return;f.dataset.headerSubmitted='1';});
 document.addEventListener('click',e=>{
  const a=e.target.closest('a[href]');if(!a||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||a.target==='_blank'||a.hasAttribute('download'))return;
  if(a.hasAttribute('data-nav-back'))applyBack();
  const target=safe(a.href);const outcome=a.hasAttribute('data-nav-outcome')||a.closest('[data-journal-transport-check],[data-engine-recovery]');
  if(pending()&&!outcome&&!(a.getAttribute('href')||'').startsWith('#')){e.preventDefault();e.stopImmediatePropagation();warn();return;}
  if(!target||!safe(location.href)||a.closest('.account-menu'))return;
  const dest=new URL(target,location.origin).pathname;
  if(a.closest('#main-navigation')){delete state.links[dest];state.restore=null;save();return;}
  if(a.hasAttribute('data-purchase-chooser')){state.restore=null;save();return;}
  if(categoryBack&&(a.hasAttribute('data-nav-back')||a.closest('#page-breadcrumb'))){state.restore=null;save();return;}
  if(a.hasAttribute('data-purchase-inventory')){
   const source=entryURL(state.links[current]),list=source&&new URL(source,location.origin);
   if(list&&list.pathname==='/pembelian'&&['penawaran','pemesanan'].includes(list.searchParams.get('tab')))a.href=source;
  }
  if(dest===current)return;
  const backControl=a.hasAttribute('data-nav-back')||a.hasAttribute('data-nav-cancel')||a.closest('#page-breadcrumb'),parent=resolvedParent()||fallback;
  if(backControl||parent&&new URL(parent,location.origin).pathname===dest){
   const entry=state.links[current],returnURL=entryURL(entry),sameParent=returnURL&&new URL(returnURL,location.origin).pathname===dest;
   // Explicit links keep their own query. Only an unqualified breadcrumb/Back
   // may recover its prior filter; a canonical cancel never creates a reverse origin.
   if(backControl&&sameParent&&!new URL(target,location.origin).search)a.href=returnURL;
   const actual=safe(a.href);state.restore=sameParent&&actual===returnURL?{...entry,path:dest}:null;
   const reverse=entryURL(state.links[dest]);if(reverse&&new URL(reverse,location.origin).pathname===current)delete state.links[dest];save();return;
  }
  let url=safe(current===location.pathname?location.href:current),y=scrollY,anchor='';
  const row=a.closest('[data-navigation-list-page]');
  if(row){const u=new URL(url,location.origin);u.searchParams.set(row.dataset.navigationListKey||'page',row.dataset.navigationListPage);url=safe(u.href);anchor=target;if(u.search!==location.search)y=0;}
  state.links[dest]={url,y,anchor,at:now()};state.arrival={requested:dest,entry:state.links[dest],at:now()};save();
 },true);
 function restore(){const r=state.restore;if(!r||r.path!==location.pathname)return;if(!entryURL(r)){state.restore=null;save();return;}let attempts=0;
  const run=()=>{if(!entryURL(r)){state.restore=null;save();return;}const loading=document.getElementById('loading-state');if(loading&&getComputedStyle(loading).display!=='none'){if(++attempts<100)setTimeout(run,100);return;}
   state.restore=null;save();let anchor=null;if(r.anchor)anchor=[...main.querySelectorAll('a[href]')].find(a=>safe(a.href)===r.anchor&&!a.closest('#page-scaffold')&&a.getClientRects().length);
   if(anchor){anchor.focus({preventScroll:true});anchor.scrollIntoView({block:'center'});}else scrollTo(0,Math.max(0,Math.min(Number(r.y)||0,1000000)));
  };run();}
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',restore,{once:true});else restore();
 addEventListener('pageshow',e=>{if(e.persisted){for(const f of main.querySelectorAll('form'))delete f.dataset.headerSubmitted;applyBack();}});
})();</script>'''

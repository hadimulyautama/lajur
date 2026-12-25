"""Goods-only, nonposting adapter on the shared procurement document engine.

The router owns authentication/CSRF and a read snapshot. PostgreSQL owns master
resolution, purpose immutability and write-time locking. This module never posts.
"""
from copy import deepcopy
from datetime import date as Date
from decimal import Decimal
import os
import re
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from . import pembelian_dokumen as documents
from .isian_tanggal import parse as parse_day
from .tampilan_tanggal import hari_ini,tanggal_tampil

Invalid = documents.Invalid
BASE = '/pembelian'
DETAIL = BASE + '/dokumen/'
KINDS = ('penawaran', 'pesanan')
CONTROL = frozenset(('csrf', 'company', 'permintaan', 'event', 'revisi',
                     'jenis', 'aksi', 'alasan', 'sumber', 'fingerprint'))
HEADER = documents.HEADER - {'item'} | {'tujuan'}
ITEM = documents.ITEM | {'produk_revisi', 'mode_pajak', 'pajak_id', 'versi_pajak'}
TAX_MODES = ('belum_ditetapkan', 'tanpa_pajak', 'belum_termasuk', 'termasuk')
STATES = {**documents.STATES, 'dipesan': 'Pemesanan sudah dibuat'}
ORDER_STATES = ('belum_diterima', 'diterima_sebagian', 'selesai', 'dibatalkan')
CONVERSION_LIMIT = documents.CONVERSION_LIMIT
PURPOSE = "EXISTS(SELECT FROM lajur.versi_dokumen_pembelian65 purpose WHERE(purpose.perusahaan_id,purpose.dokumen_id,purpose.revisi)=(d.perusahaan_id,d.id,1)AND purpose.snapshot->>'tujuan'='stok')"


def blank_item():
    return dict(id=str(uuid4()), produk='', nama='', jenis='', merek='', model='',
                spesifikasi='', deskripsi='', jumlah='1', satuan='', harga='',
                produk_revisi='', mode_pajak='belum_ditetapkan', pajak_id='', versi_pajak='')


def initial(company, csrf, kind='penawaran', record=None):
    if kind not in KINDS:
        raise Invalid('jenis', 'Jenis dokumen tidak tersedia.')
    raw = deepcopy(record['snapshot']['isian']) if record else dict(
        tujuan='stok', pemasok='', tanggal=hari_ini().isoformat(), berlaku_sampai='',
        nomor_pemasok='', termin='', referensi='', pesan='', item=[blank_item()])
    raw['tujuan'] = 'stok'
    return dict(csrf=csrf, company=str(company), permintaan=str(uuid4()), event=str(uuid4()),
                revisi=str(record['revisi'] if record else 0), jenis=kind,
                aksi='simpan', alasan='', sumber='', fingerprint='', raw=raw)


def _day(value):
    try:
        return parse_day(value).isoformat()
    except (ValueError, TypeError, AttributeError):
        raise Invalid('tanggal', 'Periksa tanggal dokumen.') from None


def normalize_input(raw):
    """Normalize user text only; master facts are always resolved by the RPC."""
    if type(raw) is not dict or set(raw) != documents.HEADER | {'tujuan'} or raw['tujuan'] != 'stok':
        raise Invalid('dokumen', 'Isian Pembelian barang tidak lengkap atau tujuan tidak sesuai.')
    if type(raw['item']) is not list or not 1 <= len(raw['item']) <= documents.MAX_ITEMS:
        raise Invalid('item', 'Isi 1 sampai 40 baris barang.')
    extras = []
    plain = deepcopy(raw)
    del plain['tujuan']
    for index, row in enumerate(raw['item']):
        prefix = 'item.' + str(index) + '.'
        if type(row) is not dict or set(row) != ITEM:
            raise Invalid(prefix+'produk', 'Periksa kelengkapan barang '+str(index+1)+'.')
        for asset_field in ('jenis', 'merek', 'model', 'spesifikasi'):
            if type(row[asset_field]) is not str or row[asset_field].strip():
                raise Invalid(prefix+asset_field, 'Rincian aset tidak dipakai pada Penawaran/Pemesanan barang.')
        product = documents.ident(row['produk'], prefix+'produk')
        revision = row['produk_revisi']
        if type(revision) is not str or not re.fullmatch('[1-9][0-9]{0,8}', revision):
            raise Invalid(prefix+'produk_revisi', 'Pilih kembali produk dan revisi yang sah.')
        unit = documents.text(row['satuan'], prefix+'satuan', 24, required=True)
        if not re.fullmatch('[a-z0-9][a-z0-9_-]{0,23}', unit):
            raise Invalid(prefix+'satuan', 'Pilih satuan produk yang sah.')
        mode = row['mode_pajak']
        if type(mode) is not str or mode not in TAX_MODES:
            raise Invalid(prefix+'mode_pajak', 'Pilih estimasi pajak yang tersedia.')
        tax = documents.ident(row['pajak_id'], prefix+'pajak_id', optional=True)
        version = documents.ident(row['versi_pajak'], prefix+'versi_pajak', optional=True)
        if mode in ('termasuk', 'belum_termasuk'):
            if not tax or not version:
                raise Invalid(prefix+'pajak_id', 'Pilih katalog dan versi pajak efektif.')
        elif tax or version:
            raise Invalid(prefix+'mode_pajak', 'Pilihan ini tidak membawa katalog atau versi pajak.')
        plain['item'][index] = {key:row[key] for key in documents.ITEM}
        plain['item'][index].update(produk=product, satuan=unit)
        extras.append(dict(produk_revisi=revision, mode_pajak=mode, pajak_id=tax, versi_pajak=version))
    result = documents.normalize_input(plain)
    result['tujuan'] = 'stok'
    for row, extra in zip(result['item'], extras):
        row.update(extra)
    return result


def parse(data):
    """Return all operator input before semantic validation, including bad numbers."""
    pairs = list(data.multi_items())
    if len(pairs)>1200 or len({k for k,v in pairs})!=len(pairs) or any(
            type(k) is not str or type(v) is not str or len(v)>2000 for k,v in pairs):
        raise Invalid('dokumen', 'Kolom berulang, terlalu panjang atau tidak sesuai; isian belum disimpan.')
    values = dict(pairs)
    if not CONTROL <= values.keys():
        raise Invalid('dokumen', 'Kontrol formulir belum lengkap.')
    for key in ('company', 'permintaan', 'event'):
        documents.ident(values[key], key)
    documents.ident(values['sumber'], 'sumber', optional=True)
    if not re.fullmatch(r'0|[1-9][0-9]{0,9}', values['revisi']) or int(values['revisi'])>2147483646:
        raise Invalid('revisi', 'Revisi dokumen tidak sah.')
    if values['fingerprint'] and not re.fullmatch('[0-9a-f]{64}', values['fingerprint']):
        raise Invalid('fingerprint', 'Identitas pratinjau tidak sah.')
    if values['jenis'] not in KINDS:
        raise Invalid('jenis', 'Jenis dokumen tidak tersedia.')
    action = values['aksi']
    row_action = re.fullmatch(r'(hapus_baris|pilih_produk|pilih_pajak)\.(0|[1-9][0-9]?)', action)
    if action not in ('simpan','tambah_baris','cari') and not row_action:
        raise Invalid('aksi', 'Tindakan formulir tidak tersedia.')
    lookup = {}
    if values['sumber']:
        fields = {'tujuan','tanggal','referensi'}
        if set(values) != CONTROL | fields or values['jenis']!='pesanan' or values['revisi']!='0' or action!='simpan' or values['tujuan']!='stok':
            raise Invalid('sumber', 'Konversi memakai seluruh versi Penawaran sumber; tidak menerima baris pengganti.')
        raw = dict(tujuan='stok', tanggal=values['tanggal'], referensi=values['referensi'])
    else:
        rows = {}
        for key, value in pairs:
            if key in CONTROL | HEADER:
                continue
            choice_field = re.fullmatch(r'lookup\.(pemasok|(?:produk|pajak)\.(?:0|[1-9][0-9]?))\.(q|page)', key)
            if choice_field:
                lookup.setdefault(choice_field[1], {})[choice_field[2]] = value
                continue
            match = re.fullmatch(r'item\.(0|[1-9][0-9]?)\.([a-z_]+)', key)
            if not match or match[2] not in ITEM:
                raise Invalid('dokumen', 'Kolom formulir tidak dikenal.')
            rows.setdefault(int(match[1]), {})[match[2]] = value
        if not HEADER <= values.keys() or not rows or sorted(rows)!=list(range(len(rows))) or len(rows)>documents.MAX_ITEMS or any(set(row)!=ITEM for row in rows.values()):
            raise Invalid('item', 'Isian barang belum lengkap; tidak ada perubahan disimpan.')
        if values['tujuan']!='stok' or row_action and int(row_action[2])>=len(rows):
            raise Invalid('item', 'Tujuan atau baris formulir tidak sesuai.')
        raw = {key:values[key] for key in HEADER}
        raw['item'] = [rows[i] for i in range(len(rows))]
    result = {**{key:values[key] for key in CONTROL}, 'raw':raw}
    for target, state in lookup.items():
        if target!='pemasok' and int(target.split('.')[1])>=len(raw['item']):
            raise Invalid('pilihan', 'Baris pencarian tidak tersedia.')
        if set(state)!={'q','page'}:
            raise Invalid('pilihan', 'Kontrol pencarian belum lengkap.')
    # View state never belongs to raw input, snapshots or canonical receipt payloads.
    nondefault = {k:v for k,v in lookup.items() if v!={'q':'','page':'1'}}
    if nondefault:result['lookup']=nondefault
    return result


def lookup_state(values, target):
    state = values.get('lookup', {}).get(target, {'q':'', 'page':'1'})
    query, number = state['q'], state['page']
    if type(query) is not str or len(query)>160 or type(number) is not str or not re.fullmatch(r'[1-9][0-9]{0,4}', number) or int(number)>10000:
        raise Invalid('pilihan', 'Pencarian maksimal 160 karakter dan halaman 1–10000; isian dokumen tetap.')
    return dict(q=query, page=int(number))


def lookup_action(values, query_pairs):
    result = deepcopy(values)
    params = dict(query_pairs)
    if len(query_pairs)!=len(params) or set(params)!={'pilihan','halaman'}:
        raise Invalid('pilihan', 'Tujuan pencarian tidak sah; dokumen belum disimpan.')
    target, direction = params['pilihan'], params['halaman']
    match = re.fullmatch(r'(produk|pajak)\.(0|[1-9][0-9]?)', target)
    if target not in ('semua','pemasok') and (not match or int(match[2])>=len(values['raw']['item'])):
        raise Invalid('pilihan', 'Baris pencarian tidak tersedia.')
    if target.startswith('pajak.'):_day(values['raw']['tanggal'])
    if direction not in ('cari','sebelumnya','berikutnya') or target=='semua' and direction!='cari':
        raise Invalid('pilihan', 'Tindakan pencarian tidak tersedia.')
    targets = list(result.get('lookup', {})) if target=='semua' else [target]
    for key in targets:
        state = lookup_state(result, key)
        number = 1 if direction=='cari' else max(1, state['page']+(-1 if direction=='sebelumnya' else 1))
        if number>10000:raise Invalid('pilihan', 'Batas halaman pencarian tercapai.')
        result.setdefault('lookup', {})[key] = dict(q=state['q'], page=str(number))
    result['aksi']='simpan'
    result['fingerprint']=''
    return result


def conversion_input(raw):
    if type(raw) is not dict or set(raw)!={'tujuan','tanggal','referensi'} or raw['tujuan']!='stok':
        raise Invalid('sumber', 'Isian konversi Penawaran tidak sesuai.')
    return dict(tujuan='stok', tanggal=_day(raw['tanggal']),
                referensi=documents.text(raw['referensi'], 'referensi', 160))


def edit_rows(values, *, record=None):
    result = deepcopy(values)
    if values.get('sumber') or record and record['snapshot'].get('asal_penawaran') and not re.fullmatch(r'pilih_pajak\.(0|[1-9][0-9]?)', values['aksi']):
        raise Invalid('item', 'Pesanan bersumber mempertahankan seluruh baris Penawaran; pemesanan sebagian belum tersedia.')
    rows = result['raw']['item']; action = result['aksi']
    if action=='tambah_baris' or action.startswith('hapus_baris.'):
        result.pop('lookup',None)  # Row-index view state cannot follow a different item.
    if action=='tambah_baris':
        if len(rows)>=documents.MAX_ITEMS:
            raise Invalid('item', 'Maksimal 40 baris barang.')
        rows.append(blank_item())
    elif re.fullmatch(r'hapus_baris\.(0|[1-9][0-9]?)', action):
        index = int(action.split('.')[1])
        if index>=len(rows) or len(rows)==1:
            raise Invalid('item', 'Sisakan minimal satu baris barang.')
        del rows[index]
    elif re.fullmatch(r'pilih_(produk|pajak)\.(0|[1-9][0-9]?)', action):
        if int(action.split('.')[1])>=len(rows):
            raise Invalid('item', 'Baris pilihan tidak tersedia.')
        # Controller fills only the chosen metadata from a scoped read lookup.
    else:
        raise Invalid('aksi', 'Tidak ada perubahan baris.')
    result['aksi'] = 'simpan'
    result['fingerprint'] = ''
    return result


def duplicate_values(record):
    raw = deepcopy(record['snapshot']['isian'])
    raw.update(tujuan='stok', tanggal=hari_ini().isoformat(), berlaku_sampai='', nomor_pemasok='')
    for row in raw['item']:
        row['id'] = str(uuid4())
    return raw


def get(conn, doc):
    row = conn.execute(documents.READ+' WHERE d.id=%s AND '+PURPOSE, (doc,)).fetchone()
    return dict(zip(documents.NAMES,row)) if row else None


VERSION_READ = '''SELECT d.id,d.jenis,d.nomor,v.id,v.revisi,v.status,v.tanggal,v.total_minor,v.snapshot,
 s.pesanan_id,src.penawaran_id,src.versi_penawaran
 FROM lajur.dokumen_pembelian65 d JOIN lajur.versi_dokumen_pembelian65 v
 ON(v.perusahaan_id,v.dokumen_id)=(d.perusahaan_id,d.id)
 LEFT JOIN lajur.asal_pesanan_pembelian65 s ON(s.perusahaan_id,s.penawaran_id)=(d.perusahaan_id,d.id)
 LEFT JOIN lajur.asal_pesanan_pembelian65 src ON(src.perusahaan_id,src.pesanan_id)=(d.perusahaan_id,d.id)'''
RECEIPT_ACTOR = '''v.pengguna_id=(SELECT pengguna_id FROM lajur.konteks())
 AND v.prinsipal=session_user::name AND v.prinsipal_oid=(SELECT oid FROM pg_roles WHERE rolname=session_user)'''


def by_version(conn, version):
    version = UUID(documents.ident(str(version), 'versi'))
    row = conn.execute(VERSION_READ+' WHERE v.id=%s AND '+PURPOSE, (version,)).fetchone()
    return dict(zip(documents.NAMES,row)) if row else None


def get_revision(conn, doc, revision):
    if type(revision) is not int or not 1<=revision<=2147483647:
        raise Invalid('revisi', 'Revisi dokumen tidak sah.')
    row = conn.execute(VERSION_READ+' WHERE d.id=%s AND v.revisi=%s AND '+PURPOSE, (doc,revision)).fetchone()
    return dict(zip(documents.NAMES,row)) if row else None


def request_status(conn, key):
    key = UUID(documents.ident(str(key), 'permintaan'))
    row = conn.execute('''SELECT v.dokumen_id FROM lajur.versi_dokumen_pembelian65 v
     JOIN lajur.dokumen_pembelian65 d ON(d.perusahaan_id,d.id)=(v.perusahaan_id,v.dokumen_id)
     WHERE v.permintaan_id=%s AND '''+PURPOSE+' AND '+RECEIPT_ACTOR, (key,)).fetchone()
    return row[0] if row else None


def known_request(conn, doc, values, raw, action, source=None):
    """Recover only an exact committed writer payload, before resolving masters.

    `raw` is the exact outgoing RPC payload, not a display-date FormData dict.
    This helper intentionally never normalizes or consults mutable master data.
    """
    key = UUID(documents.ident(values['permintaan'], 'permintaan'))
    row = conn.execute('''SELECT v.dokumen_id,v.id,v.payload,('''+RECEIPT_ACTOR+''')
     FROM lajur.versi_dokumen_pembelian65 v JOIN lajur.dokumen_pembelian65 d
     ON(d.perusahaan_id,d.id)=(v.perusahaan_id,v.dokumen_id)
     WHERE v.permintaan_id=%s AND '''+PURPOSE, (key,)).fetchone()
    if row is None:
        return None
    payload = deepcopy(raw)
    fingerprint = values.get('fingerprint', '')
    if fingerprint:
        if '_pratinjau' in payload and payload['_pratinjau']!=fingerprint:
            raise Invalid('permintaan', 'Pratinjau permintaan berbeda; pertahankan hasil asli.')
        payload['_pratinjau'] = fingerprint
    source = source if source is not None else values.get('sumber') or None
    expected = dict(dokumen=str(doc),event=str(UUID(values['event'])),basis_revisi=int(values['revisi']),
        aksi=action,jenis=values['jenis'],isian=payload,sumber=str(UUID(str(source))) if source else None,
        alasan=values.get('alasan','').strip(' '),kontrak=65)
    if not row[3] or str(row[0])!=str(doc) or str(row[1])!=expected['event'] or row[2]!=expected:
        raise Invalid('permintaan', 'Permintaan sudah dipakai untuk isian atau pengguna berbeda. Pertahankan hasil asli.')
    return row[0]


def listing(conn, kind, *, q='', status='semua', page=1, size=20):
    if kind not in KINDS or type(q) is not str or len(q)>160 or status not in ('semua',*STATES) or type(page) is not int or not 1<=page<=100000 or type(size) is not int or size not in (10,20,50,100):
        raise Invalid('filter', 'Filter atau halaman dokumen tidak sah.')
    state = "CASE WHEN s.pesanan_id IS NOT NULL THEN 'dipesan' ELSE v.status END"
    where = ' WHERE '+PURPOSE+''' AND d.jenis=%s
     AND strpos(lower(d.nomor||' '||coalesce(v.snapshot->'pemasok'->>'nama','')||' '||(v.snapshot->'isian'->'item')::text),lower(%s))>0
     AND(%s='semua' OR '''+state+'=%s)'
    rows = conn.execute(documents.READ+where+' ORDER BY v.tanggal DESC,d.id LIMIT %s OFFSET %s',
                        (kind,q,status,status,size+1,(page-1)*size)).fetchall()
    items = [dict(zip(documents.NAMES,row)) for row in rows[:size]]
    for item in items:
        item['stage_status'] = 'dipesan' if item['pesanan'] else item['status']
    return dict(items=items, more=len(rows)>size)


def history(conn, doc, *, page=1, size=20):
    if get(conn, doc) is None:
        return []
    return documents.history(conn, doc, page=page, size=size)


def received(conn, company, doc):
    """Whether goods of this order arrived; the receipt reader stays the owner."""
    if os.getenv('LAJUR_RECEIVING_ENABLED') != '1':
        return False
    command = dict(company_id=str(company), id=str(doc), order_id=None, q='', page=1,
                   per_page=20, kind=None, selected=None)
    row = conn.execute("SELECT lajur.baca_penerimaan_barang68('order',%s)", (Jsonb(command),)).fetchone()[0]
    return any(Decimal(str(item['received'])) > 0 for item in row['items'])


def _payload(values, raw=None):
    raw = deepcopy(values['raw'] if raw is None else raw)
    result = conversion_input(raw) if values.get('sumber') else normalize_input(raw)
    if values.get('fingerprint'):
        result['_pratinjau'] = values['fingerprint']
    check_storage_size(result)
    return result


def canonical_payload(values, raw=None):
    """Pure syntax normalization for the exact shared-writer request body."""
    return _payload(values, raw)


def check_storage_size(raw):
    from .pembelian_dokumen_form import check_storage_size as check
    check(raw)


def preview(conn, doc, values, raw=None):
    from psycopg.types.json import Jsonb
    payload = _payload(values, raw)
    payload.pop('_pratinjau', None)
    return conn.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.pratinjau_dokumen_pengadaan67(%s,%s,%s,%s,%s)s)x",
        (doc, int(values['revisi']), values['jenis'], Jsonb(payload), UUID(values['sumber']) if values.get('sumber') else None)).fetchone()


def store(conn, doc, values, raw=None, action=None):
    payload = _payload(values, raw)
    source = UUID(values['sumber']) if values.get('sumber') else None
    action = action or ('pesan' if source else 'buat' if int(values['revisi'])==0 else 'ubah')
    return documents.store(conn, doc, values, payload, action, source=source)


def choices(conn, kind, *, q='', page=1, selected='', date=None):
    """Bounded tenant/RLS lookups; no inventory profiles or account prerequisites."""
    if kind not in ('produk','pajak','pemasok') or type(q) is not str or len(q)>160 or type(page) is not int or not 1<=page<=10000:
        raise Invalid('pilihan', 'Pencarian pilihan tidak sesuai.')
    selected = documents.ident(selected or '', 'pilihan', optional=True)
    if kind=='pemasok':
        from .aset_ui_web import lookup_choices
        result = lookup_choices(conn, 'pemasok', q=q, number=page, selected=selected)
        # Existing helper may prepend one selected item to a full page.
        return {**result, 'items':result['items'][:20]}
    if kind=='produk':
        return _products(conn, q, page, selected)
    return _taxes(conn, q, page, selected, _day(date or hari_ini().isoformat()))


def _products(conn, q, page, selected):
    projection = 'SELECT p.id,p.sku,p.nama,p.revisi,p.dasar,p.beli FROM lajur.produk p'
    valid = " p.aktif AND p.jenis='barang' AND p.dibeli"
    rows = conn.execute(projection+' WHERE'+valid+" AND strpos(lower(p.sku||' '||p.nama),lower(%s))>0 ORDER BY lower(p.nama),p.id LIMIT 21 OFFSET %s", (q,(page-1)*20)).fetchall()
    chosen = list(rows[:20])
    if selected and not any(str(row[0])==selected for row in chosen):
        exact = conn.execute(projection+' WHERE'+valid+' AND p.id=%s', (UUID(selected),)).fetchone()
        if exact:
            chosen = [exact]+chosen[:19]
    return dict(items=_product_items(conn, chosen), more=len(rows)>20, page=page)


def _product_items(conn, chosen):
    ids = [row[0] for row in chosen]
    units = conn.execute('''SELECT p.id,u.kode,u.nama,1::numeric,1::numeric FROM lajur.produk p
     JOIN lajur.satuan u ON(u.perusahaan_id,u.kode)=(p.perusahaan_id,p.dasar) WHERE p.id=ANY(%s::uuid[])
     UNION ALL SELECT k.produk_id,u.kode,u.nama,k.qty_satuan,k.qty_dasar FROM lajur.konversi_satuan k
     JOIN lajur.satuan u ON(u.perusahaan_id,u.kode)=(k.perusahaan_id,k.satuan)
     JOIN lajur.produk p ON(p.perusahaan_id,p.id)=(k.perusahaan_id,k.produk_id)
     WHERE k.produk_id=ANY(%s::uuid[]) AND k.satuan<>p.dasar ORDER BY 1,2''', (ids,ids)).fetchall() if ids else []
    grouped = {str(pid):[] for pid in ids}
    for pid, code, label, rs, rd in units:
        if len(grouped[str(pid)])>=21:
            raise Invalid('produk', 'Konversi satuan produk melebihi batas master.')
        grouped[str(pid)].append(dict(code=code,label=label,rs=str(rs),rd=str(rd)))
    return [dict(value=str(pid), label=sku+' · '+name, name=name,
        revision=str(revision), base=base, default_price='' if price is None else str(price),
        units=grouped[str(pid)]) for pid,sku,name,revision,base,price in chosen]


def _tax_query():
    # Resolve latest first, then test supported/effective. Never fall back to an older rate.
    projection = '''SELECT p.id,p.kode,p.nama,v.id,v.tarif,v.metode,v.mulai,
     coalesce(v.sampai,(SELECT min(n.mulai)-1 FROM lajur.versi_pajak n
      WHERE(n.perusahaan_id,n.pajak_id)=(v.perusahaan_id,v.pajak_id)AND n.mulai>v.mulai))akhir
     FROM lajur.pajak p JOIN LATERAL(SELECT * FROM lajur.versi_pajak x
      WHERE(x.perusahaan_id,x.pajak_id)=(p.perusahaan_id,p.id)AND x.mulai<=%s::date
      ORDER BY x.mulai DESC LIMIT 1)v ON true'''
    valid = ''' p.aktif AND p.arah='beli' AND v.metode='umum' AND v.perlakuan IN('terutang','nol')
     AND v.tarif IS NOT NULL AND(v.sampai IS NULL OR v.sampai>=%s::date)'''
    return projection, valid


def _tax_items(rows):
    return [dict(value=str(pid),label=code+' · '+name,version=str(version),rate=str(rate),
        method=method,**{'from':start.isoformat(),'until':until.isoformat() if until else ''})
        for pid,code,name,version,rate,method,start,until in rows]


def _taxes(conn, q, page, selected, day):
    projection,valid = _tax_query()
    rows = conn.execute(projection+' WHERE'+valid+" AND strpos(lower(p.kode||' '||p.nama),lower(%s))>0 ORDER BY p.kode,p.id LIMIT 21 OFFSET %s", (day,day,q,(page-1)*20)).fetchall()
    chosen = list(rows[:20])
    if selected and not any(str(row[0])==selected for row in chosen):
        exact = conn.execute(projection+' WHERE'+valid+' AND p.id=%s', (day,day,UUID(selected))).fetchone()
        if exact:
            chosen = [exact]+chosen[:19]
    return dict(items=_tax_items(chosen),more=len(rows)>20,page=page)


LAST_ORDER = '''SELECT DISTINCT ON(i->'isian'->>'produk')
  i->'isian'->>'produk',i->'isian'->>'satuan',i->'isian'->>'harga',i->'isian'->>'mode_pajak',
  i->'isian'->>'pajak_id',d.nomor,v.tanggal,v.waktu
 FROM lajur.dokumen_pembelian65 d
 JOIN LATERAL(SELECT x.* FROM lajur.versi_dokumen_pembelian65 x
  WHERE(x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id) ORDER BY x.revisi DESC LIMIT 1)v ON true
 CROSS JOIN LATERAL jsonb_array_elements(v.snapshot->'item')i
 WHERE d.jenis='pesanan' AND v.status='disetujui' AND v.pemasok_id=%s
  AND v.snapshot->>'tujuan'='stok' AND i->'isian'->>'produk'=ANY(%s::text[])
 ORDER BY i->'isian'->>'produk',v.tanggal DESC,v.waktu DESC'''
LAST_DIRECT = '''SELECT DISTINCT ON(i.produk_id)
  i.produk_id::text,i.satuan_input,trim_scale(round(i.nilai/(i.jumlah_input*100),2))::text,NULL::text,
  NULL::text,p.nomor,p.tanggal,p.waktu
 FROM lajur.pembelian_barang_stok p
 JOIN lajur.item_pembelian_barang_stok i ON(i.perusahaan_id,i.dokumen_id)=(p.perusahaan_id,p.id)
 WHERE p.jenis='masuk' AND p.pemasok_id=%s AND i.produk_id=ANY(%s::uuid[])
  AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok b
   WHERE(b.perusahaan_id,b.asal_id)=(p.perusahaan_id,p.id) AND b.jenis='balik')
 ORDER BY i.produk_id,p.tanggal DESC,p.waktu DESC'''


def last_terms(conn, supplier, products, date=None):
    """Latest agreed price, unit and PPN per product from one supplier.

    A suggestion for an editable field: nothing is stored or posted, and the
    writer still validates product, unit and tax on the document date.
    """
    if not supplier:
        return {}
    supplier = UUID(documents.ident(supplier, 'pemasok'))
    products = list(dict.fromkeys(documents.ident(value, 'produk') for value in products))
    if len(products)>documents.MAX_ITEMS:
        raise Invalid('produk', 'Maksimal 40 produk.')
    latest = {}
    for query, keys in ((LAST_ORDER, products), (LAST_DIRECT, [UUID(x) for x in products])):
        for row in conn.execute(query, (supplier, keys)).fetchall():
            if row[2] and (row[0] not in latest or row[6:8]>latest[row[0]][6:8]):
                latest[row[0]] = row
    taxes = {}
    tids = sorted({row[4] for row in latest.values() if row[4]})
    if tids:
        # The rate in force on the new date, never the version of the old order.
        day = _day(date or hari_ini().isoformat())
        projection, valid = _tax_query()
        rows = conn.execute(projection+' WHERE'+valid+' AND p.id=ANY(%s::uuid[])', (day,day,[UUID(x) for x in tids])).fetchall()
        taxes = {item['value']:item for item in _tax_items(rows)}
    result = {}
    for pid, unit, price, mode, tax, number, day, _ in latest.values():
        taxed = mode in ('termasuk','belum_termasuk')
        usable = mode=='tanpa_pajak' or taxed and tax in taxes
        result[pid] = dict(unit=unit, price=price, mode=mode if usable else '',
            tax=taxes[tax] if taxed and usable else None, number=number, date=tanggal_tampil(day))
    return result


def options(conn, values):
    """Three bounded base choices plus bulk selected metadata for at most40 rows."""
    raw = values['raw'];rows = raw.get('item', [])
    if type(rows) is not list or len(rows)>documents.MAX_ITEMS:
        raise Invalid('item', 'Maksimal 40 baris barang.')
    def maybe(value):
        try:
            return documents.ident(value, 'pilihan') if value else ''
        except Invalid:
            return ''
    supplier_state = lookup_state(values, 'pemasok')
    result = dict(pemasok=choices(conn,'pemasok', **supplier_state), produk=choices(conn,'produk'))
    result['pemasok']['q'] = supplier_state['q']
    selected_supplier = maybe(raw.get('pemasok',''))
    if selected_supplier and not any(x['value']==selected_supplier for x in result['pemasok']['items']):
        selected = choices(conn,'pemasok',selected=selected_supplier)['items']
        result['pemasok']['selected_item'] = next((x for x in selected if x['value']==selected_supplier), None)
    try:
        day = _day(raw.get('tanggal',''))
    except Invalid:
        day = None
    result['pajak'] = choices(conn,'pajak',date=day) if day else dict(items=[],more=False,page=1)
    product_map = {item['value']:item for item in result['produk']['items']}
    tax_map = {item['value']:item for item in result['pajak']['items']}
    pids = sorted({value for row in rows if (value:=maybe(row.get('produk',''))) and value not in product_map})
    tids = sorted({value for row in rows if (value:=maybe(row.get('pajak_id',''))) and value not in tax_map})
    if pids:
        selected = conn.execute("SELECT p.id,p.sku,p.nama,p.revisi,p.dasar,p.beli FROM lajur.produk p WHERE p.aktif AND p.jenis='barang' AND p.dibeli AND p.id=ANY(%s::uuid[]) ORDER BY p.id LIMIT 40", ([UUID(x) for x in pids],)).fetchall()
        product_map.update((item['value'],item) for item in _product_items(conn,selected))
    if tids and day:
        projection,valid = _tax_query()
        selected = conn.execute(projection+' WHERE'+valid+' AND p.id=ANY(%s::uuid[]) ORDER BY p.id LIMIT 40',
                                (day,day,[UUID(x) for x in tids])).fetchall()
        tax_map.update((item['value'],item) for item in _tax_items(selected))
    cache = {}
    def per_row(base, mapping, key, kind):
        output = {}
        for index, row in enumerate(rows):
            target = kind+'.'+str(index)
            state = lookup_state(values, target)
            cache_key = (kind, state['q'], state['page'])
            if cache_key not in cache:
                if state==dict(q='',page=1):cache[cache_key]=base
                elif kind=='pajak' and not day:cache[cache_key]=dict(items=[],more=False,page=1)
                else:cache[cache_key]=choices(conn,kind,**state,**({'date':day} if kind=='pajak' else {}))
            page = cache[cache_key]
            selected = mapping.get(maybe(row.get(key,'')))
            # Keep all twenty page results; a retained selection is a separate option.
            output[row['id']] = {**page, 'q':state['q'], 'selected_item':selected}
        return output
    result['produk_per_item'] = per_row(result['produk'],product_map,'produk','produk')
    result['pajak_per_item'] = per_row(result['pajak'],tax_map,'pajak_id','pajak')
    return result

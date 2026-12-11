"""Bounded invoice reads over canonical, company-scoped PostgreSQL positions.

A selected page is bounded before loading its item balances. Opening a document
never adopts it, allocates money, issues a number or creates an audit event.
"""
from .choice_paging import choice_page
from copy import deepcopy
from uuid import UUID
from .penjualan_kontrak47 import BASE, Invalid
from .list_paging import size, offset
from . import penawaran_read, penjualan_barang as legacy, penjualan47_api as api


def _uuid(value, field):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise Invalid(field, 'Identitas dokumen tidak sah.') from None


def _page(value):
    if type(value) is not int or not 1 <= value <= 100000:
        raise Invalid('halaman', 'Halaman tidak sah.')
    return value


def _record(value):
    """Presentation aliases only; preserve the immutable source snapshot."""
    if value is None:
        return None
    record = deepcopy(value)
    snapshot = record.get('snapshot') or {}
    raw = record.get('editor_isian') or snapshot.get('isian') or {}
    record['pelanggan_label'] = (snapshot.get('pelanggan') or {}).get('nama')
    record['gudang_label'] = (snapshot.get('gudang') or {}).get('nama')
    record['referensi'] = raw.get('referensi', snapshot.get('referensi', ''))
    record['neto_minor'] = snapshot.get('neto_minor', snapshot.get('total'))
    record['ppn_minor'] = snapshot.get('ppn_minor', 0 if record.get('legacy') else None)
    record['hpp_minor'] = snapshot.get('total_hpp_minor', snapshot.get('hpp_minor', snapshot.get('total_hpp')))
    return record


def source(conn, ident, *, revision=None, cutoff=None):
    ident = _uuid(ident, 'tagihan')
    if revision is not None and (type(revision) is not int or not 0 <= revision <= 2147483646):
        raise Invalid('versi', 'Versi Tagihan tidak sah.')
    return _record(api.request(conn, 'posisi_tagihan47', dict(akar=ident, versi=revision, cutoff=cutoff)))


def listing(conn, page=1, query='', status=''):
    _page(page)
    if type(query) is not str or len(query) > 160 or status not in (
            '', 'belum_dibayar', 'sebagian', 'lunas', 'kredit_pelanggan', 'dihapus'):
        raise Invalid('filter', 'Filter Tagihan tidak sah.')
    rows = api.request(conn, 'daftar_tagihan47', dict(page=page, size=size(), query=query, status=status))
    return [_record(row) for row in rows]


def editor_record(record):
    """Supply the editor's established interface without rewriting audit data."""
    value = deepcopy(record)
    value['snapshot']['isian'] = deepcopy(record['editor_isian'])
    return value


def receipt(conn, key, actor):
    row = conn.execute('SELECT akar_id,id,revisi,jenis,payload FROM lajur.peristiwa_penjualan47 '
                       'WHERE permintaan_id=%s AND pengguna_id=%s',
                       (_uuid(key, 'permintaan'), _uuid(actor, 'pengguna'))).fetchone()
    return dict(zip(('id', 'event', 'revisi', 'jenis', 'payload'), row, strict=True)) if row else None


def versions(conn, ident, page=1):
    _page(page)
    key = _uuid(ident, 'tagihan')
    rows = conn.execute("""SELECT id,revisi,aksi,tanggal,waktu,pengguna_id FROM(
      SELECT id,revisi,aksi,tanggal,waktu,pengguna_id FROM lajur.peristiwa_penjualan47 WHERE akar_id=%s AND jenis='tagihan'
      UNION ALL SELECT id,0,'buat',tanggal,waktu,pengguna_id FROM lajur.faktur_barang_stok WHERE id=%s
      )v ORDER BY revisi DESC LIMIT %s OFFSET %s""", (key, key, size()+1, offset(page))).fetchall()
    return [dict(zip(('id', 'revisi', 'aksi', 'tanggal', 'waktu', 'pengguna_id'), row, strict=True),
                 url=BASE+'/'+str(ident)+'?versi='+str(row[1])) for row in rows]


def history(conn, record, page=1):
    """All recorded changes remain visible; ineffective versions are labelled."""
    _page(page)
    target = _uuid(record['sasaran_id'], 'piutang')
    rows = conn.execute("""WITH selected AS(
      SELECT perusahaan_id,peristiwa_id,'penerimaan'::text jenis,total_minor FROM lajur.penerimaan_penjualan47 WHERE sasaran_piutang_id=%s
      UNION ALL SELECT perusahaan_id,peristiwa_id,'alokasi_dp',total_minor FROM lajur.alokasi_dp_penjualan47 WHERE sasaran_piutang_id=%s
      UNION ALL SELECT perusahaan_id,peristiwa_id,'retur',total_minor FROM lajur.retur_penjualan47 WHERE sasaran_piutang_id=%s
      UNION ALL SELECT r.perusahaan_id,r.peristiwa_id,'refund',r.total_minor FROM lajur.refund_penjualan47 r
       JOIN lajur.retur_penjualan47 o ON(o.perusahaan_id,o.peristiwa_id)=(r.perusahaan_id,r.retur_peristiwa_id)
       WHERE o.sasaran_piutang_id=%s)
      SELECT e.akar_id,e.id,r.nomor,s.jenis,e.revisi,e.aksi,e.tanggal,e.waktu,s.total_minor,
       NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi)efektif
      FROM selected s JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(s.perusahaan_id,s.peristiwa_id)
      JOIN lajur.akar_penjualan47 r ON(r.perusahaan_id,r.id)=(e.perusahaan_id,e.akar_id)
      ORDER BY e.ordinal DESC LIMIT %s OFFSET %s""", (target, target, target, target, size()+1, offset(page))).fetchall()
    # Do not synthesize mutation/detail routes until the router supplies them.
    slugs={'penerimaan':'penerimaan','alokasi_dp':'alokasi-dp','retur':'retur','refund':'refund'}
    result=[]
    for row in rows:
        item=dict(zip(('akar_id','id','nomor','jenis','revisi','aksi','tanggal','waktu','jumlah_minor','efektif'),row,strict=True))
        target=BASE+'/'+slugs[item['jenis']]+'/'+str(item['akar_id'])
        item['url']=target if item['efektif'] else target+'?versi='+str(item['revisi'])
        result.append(item)
    return result


def journals(conn, ident, page=1):
    _page(page)
    key = _uuid(ident, 'tagihan')
    rows = conn.execute("""SELECT id,nomor,revisi,aksi,kaki,tanggal,asal_jurnal_id FROM(
      SELECT j.id,n.nomor,e.revisi,e.aksi,k.kaki,j.tanggal,k.asal_jurnal_id
      FROM lajur.peristiwa_penjualan47 e JOIN lajur.kaki_jurnal_penjualan47 k
       ON(k.perusahaan_id,k.peristiwa_id)=(e.perusahaan_id,e.id)
      JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(k.perusahaan_id,k.jurnal_id)
      LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id)
      WHERE e.akar_id=%s
      UNION ALL SELECT j.id,n.nomor,0,'buat','catat',j.tanggal,NULL::uuid FROM lajur.faktur_barang_stok f
      JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(f.perusahaan_id,f.jurnal_id)
      LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id)
      WHERE f.id=%s AND NOT EXISTS(SELECT FROM lajur.kaki_jurnal_penjualan47 k WHERE(k.perusahaan_id,k.jurnal_id)=(j.perusahaan_id,j.id))
      )v ORDER BY revisi DESC,kaki,id LIMIT %s OFFSET %s""", (key, key, size()+1, offset(page))).fetchall()
    return [dict(zip(('id', 'nomor', 'revisi', 'aksi', 'kaki', 'tanggal', 'asal_jurnal_id'), row, strict=True),
                 url='/jurnal/'+str(row[0])) for row in rows]


def choices(conn, kind, query='', selected=(), page=1, *, bounded=False):
    _page(page)
    if type(query) is not str or len(query) > 160 or len(selected) > 40:
        raise Invalid('pilihan', 'Pencarian tidak sah.')
    if kind in ('produk', 'pelanggan', 'ppn'):
        return penawaran_read.choices(conn, kind, query, selected, page, bounded=bounded)
    if kind in ('gudang', 'piutang', 'pendapatan'):
        # Legacy lookup already mirrors canonical account classification. Fetch
        # each selected value only when redisplaying an existing limited form.
        if len(selected) > 1 and kind != 'pendapatan':
            raise Invalid('pilihan', 'Pilih satu nilai.')
        result = legacy.choices(conn, kind, query, selected[0] if selected else None, page, bounded=bounded)
        if kind == 'pendapatan' and len(selected) > 1:
            rows = conn.execute('SELECT kode,nama,aktif FROM lajur.rekening WHERE kode=ANY(%s::text[])',
                                (list(selected),)).fetchall()
            retained = [dict(value=row[0], label=row[0]+' · '+row[1]+(' · Diarsipkan' if not row[2] else '')) for row in rows]
            result = choice_page(result['items'], retained, page=page, more=result['more'], bounded=bounded)
        return result
    raise Invalid('pilihan', 'Jenis pilihan belum tersedia.')


def options(conn, values):
    raw = values['raw']
    def chosen(entries):
        return tuple(dict.fromkeys(str(value) for value in entries if value))
    result = {kind: choices(conn, kind, selected=selected) for kind, selected in (
        ('pelanggan', chosen([raw.get('pelanggan')])),
        ('produk', chosen(row.get('produk') for row in raw.get('item', []))),
        ('ppn', chosen(row.get('versi_ppn') for row in raw.get('item', []))),
        ('gudang', chosen([raw.get('gudang')])),
        ('piutang', chosen([raw.get('akun_piutang')])),
        ('pendapatan', chosen(row.get('akun') for row in raw.get('akun_pendapatan', []))))}
    result['dp'] = dict(items=[], more=False, page=1)
    if raw.get('mode') == 'dari_pengiriman' and raw.get('sumber'):
        details = values.get('_source_details')
        if details is None:
            sources = [_uuid(row['pengiriman'], 'pengiriman') for row in raw['sumber']]
            current = _uuid(values['ident'], 'tagihan') if values.get('mode_aksi')=='ubah' else None
            details = api.request(conn, 'rincian_sumber_tagihan53', dict(ids=sources, tagihan=current))
        result['sumber'] = _shipment_context(details)
        funds = api.request(conn, 'daftar_dana_pesanan53', dict(order=_uuid(details['pesanan']['id'], 'pesanan'), page=1, limit=40))
        result['dp'] = dict(items=[dict(value=str(fund['id']), label=fund['nomor'],
            data=dict(versi=str(fund['peristiwa_id']), tersedia_minor=fund['tersedia_minor'],
                      usulan=fund.get('usulan', {}))) for fund in funds[:40]],
                           more=len(funds)>40, page=1)
    return result


def _shipment_context(details):
    order = details['pesanan']
    return dict(pesanan_id=order['id'], pesanan_nomor=order['nomor'],
                pelanggan_label=(order['snapshot'].get('pelanggan') or {}).get('nama', ''),
                nomor=', '.join(row['nomor'] for row in details['pengiriman']))


def values_from_shipments(conn, ids, active, request):
    """Prepare a new, unsaved form from exact current shipment versions."""
    from . import tagihan47_form
    from uuid import uuid4
    versions = [_uuid(value, 'pengiriman') for value in ids]
    if not 1 <= len(versions) <= 40 or len(set(versions)) != len(versions):
        raise Invalid('sumber', 'Pilih satu sampai40 Pengiriman yang berbeda.')
    details = api.request(conn, 'rincian_sumber_tagihan53', dict(ids=versions))
    values = tagihan47_form.initial(active, request)
    order_raw = details['pesanan']['snapshot']['isian']
    raw = values['raw']
    raw.update({key: deepcopy(order_raw[key]) for key in ('pelanggan', 'termin', 'referensi', 'harga_termasuk_pajak', 'pesan')})
    day = max([legacy.today().isoformat(), *(row['tanggal'] for row in details['pengiriman'])])
    due = max(row['jatuh_tempo'] for row in details['pengiriman'])
    raw.update(mode='dari_pengiriman', gudang='', tanggal=day, jatuh_tempo=due if due>=day else '',
               akun_piutang='', item=[], akun_pendapatan=[], sumber=[], alokasi_dp=[],
               tanggal_pajak='', kejadian_pajak='', alasan_penyesuaian='')
    for source in details['pengiriman']:
        row = deepcopy(source['isian_item']); item = str(uuid4()); row['id'] = item
        row['jumlah'] = source['jumlah_tersisa']
        tax = (source['snapshot'].get('pajak47') or {}).get('pajak') or {}
        row['versi_ppn'] = tax.get('versi_id', '')
        raw['item'].append(row)
        raw['akun_pendapatan'].append(dict(item=item, akun=source['akun_pendapatan']))
        raw['sumber'].append(dict(item=item, pengiriman=source['id'], jumlah=row['jumlah']))
    values['_source_details'] = details
    return values

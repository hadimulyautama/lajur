"""Current expense list projection; no writer, mutation, or per-row DB calls.

Amounts are canonical minor units. Dibayar includes directly paid items
and effective, anchor-aware payments; sisa includes payable items only.
Draft totals remain zero because no canonical posting exists yet.
"""
from datetime import date
from uuid import UUID

from . import dokumen_biaya_hapus_gate as removal
from . import dokumen_biaya_koreksi_gate as correction
from . import dokumen_biaya_parsial_gate as partial
from . import koreksi_item_gate as payment_reversal
from .list_paging import offset as list_offset, sql as list_sql

STATUSES = ('semua', 'draf', 'belum', 'sebagian', 'lunas')
KINDS = ('semua', 'sekali', 'berulang')
ORDERS = {
    'tanggal_desc': 'd.tanggal DESC,d.id',
    'tanggal_asc': 'd.tanggal ASC,d.id',
    'jumlah_desc': 'd.total DESC,d.tanggal DESC,d.id',
    'jumlah_asc': 'd.total ASC,d.tanggal DESC,d.id',
    'nomor_asc': 'd.nomor ASC,d.id',
}


def _date(value):
    if value in ('', None):
        return None
    if type(value) is date:
        return value
    if not isinstance(value, str):
        raise ValueError('Tanggal filter tidak valid.')
    try:
        result = date.fromisoformat(value)
    except ValueError:
        raise ValueError('Tanggal filter tidak valid.') from None
    if result.isoformat() != value:
        raise ValueError('Tanggal filter harus YYYY-MM-DD.')
    return result


def _filters(q, status, page, mulai, sampai, penerima, urut, jenis='semua'):
    if not isinstance(q, str) or len(q) > 100 or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in q):
        raise ValueError('Pencarian biaya tidak valid.')
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError('Status biaya tidak valid.')
    if not isinstance(jenis,str) or jenis not in KINDS:
        raise ValueError('Jenis biaya tidak valid.')
    if not isinstance(urut, str) or urut not in ORDERS:
        raise ValueError('Urutan biaya tidak valid.')
    start, end = _date(mulai), _date(sampai)
    if start and end and start > end:
        raise ValueError('Tanggal awal tidak boleh melewati tanggal akhir.')
    if penerima in ('', None):
        person = ''
    else:
        try:
            person = str(UUID(str(penerima)))
        except (ValueError, AttributeError, TypeError):
            raise ValueError('Penerima filter tidak valid.') from None
    return (q.strip(), status, start, end, person, jenis, list_offset(page))


def _query(*, corrected, anchored, reversals, active_filter, order, recurring=False):
    """Only fixed schema variants and the closed ORDER BY map enter SQL."""
    if order not in ORDERS:
        raise ValueError('Urutan biaya tidak valid.')
    if active_filter and not corrected:
        raise RuntimeError('Metadata koreksi dan penghapusan biaya tidak lengkap.')
    if corrected:
        identity = 'akar.nomor'
        joins = """
        LEFT JOIN lajur.koreksi_dokumen_biaya prev
          ON (prev.perusahaan_id,prev.pengganti_id)=(d.perusahaan_id,d.id)
        JOIN lajur.draf_dokumen_biaya akar
          ON (akar.perusahaan_id,akar.id)=(d.perusahaan_id,coalesce(prev.akar_id,d.id))
        """
        leaf = """
        AND NOT EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya nxt
          WHERE (nxt.perusahaan_id,nxt.asal_id)=(d.perusahaan_id,d.id))
        """
    else:
        identity, joins, leaf = 'd.nomor', '', ''

    if recurring:
        # Origin is immutable persisted lineage, never inferred from document text.
        root = 'coalesce(prev.akar_id,d.id)' if corrected else 'd.id'
        joins += '''
        LEFT JOIN lajur.asal_biaya_berulang58 asal58
          ON (asal58.perusahaan_id,asal58.dokumen_akar_id)=(d.perusahaan_id,'''+root+''')
        '''
        origin = 'asal58.jadwal_akar_id,asal58.versi_id,asal58.ordinal'
    else:
        origin = 'NULL::uuid jadwal_akar_id,NULL::uuid versi_id,NULL::integer ordinal'

    if anchored:
        payments_cte = ''
        payment_join = ''
        paid = 'i.dibayar'
    else:
        exclude_reversed = """
        WHERE NOT EXISTS(SELECT FROM lajur.koreksi_pembayaran_item k
          WHERE (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id))
        """ if reversals else ''
        payments_cte = """
        pembayaran AS (
          SELECT p.perusahaan_id,p.dokumen_id,p.urutan,sum(p.jumlah) dibayar
          FROM lajur.pembayaran_item_biaya p
          JOIN dokumen d ON (d.perusahaan_id,d.id)=(p.perusahaan_id,p.dokumen_id)
          """ + exclude_reversed + """
          GROUP BY p.perusahaan_id,p.dokumen_id,p.urutan
        ),
        """
        payment_join = """
        LEFT JOIN pembayaran bayar
          ON (bayar.perusahaan_id,bayar.dokumen_id,bayar.urutan)
             =(i.perusahaan_id,i.dokumen_id,i.urutan)
        """
        paid = 'coalesce(bayar.dibayar,0)'

    return """
    WITH parameter AS (
      SELECT %s::text q,%s::text status,%s::date mulai,%s::date sampai,%s::text penerima,%s::text jenis
    ), dokumen AS (
      SELECT d.perusahaan_id,d.id,""" + identity + """ nomor,d.nomor nomor_fisik,
        d.tanggal,d.referensi,d.item,jsonb_array_length(d.item) n,p.jurnal_id IS NOT NULL is_posted,
        """ + origin + """
      FROM lajur.draf_dokumen_biaya d
      """ + joins + """
      LEFT JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id,p.id)=(d.perusahaan_id,d.id)
      CROSS JOIN parameter f
      WHERE (f.mulai IS NULL OR d.tanggal>=f.mulai)
        AND (f.sampai IS NULL OR d.tanggal<=f.sampai)
      """ + leaf + active_filter + """
    ), """ + payments_cte + """
    item_saldo AS (
      SELECT i.perusahaan_id,i.dokumen_id,sum(i.jumlah) total,
        sum(CASE WHEN i.mode_bayar='langsung' THEN i.jumlah ELSE """ + paid + """ END) dibayar,
        sum(CASE WHEN i.mode_bayar='terutang' THEN i.jumlah-""" + paid + """ ELSE 0 END) sisa
      FROM lajur.item_dokumen_biaya i
      JOIN dokumen d ON (d.perusahaan_id,d.id)=(i.perusahaan_id,i.dokumen_id)
      """ + payment_join + """
      GROUP BY i.perusahaan_id,i.dokumen_id
    ), penerima_baris AS (
      SELECT i.perusahaan_id,i.dokumen_id,i.penerima_id::text penerima_id,i.nama_penerima nama
      FROM lajur.item_dokumen_biaya i
      JOIN dokumen d ON (d.perusahaan_id,d.id)=(i.perusahaan_id,i.dokumen_id)
      WHERE d.is_posted
      UNION ALL
      SELECT d.perusahaan_id,d.id,x.item->>'penerima',
        coalesce(k.nama,'Penerima tidak tersedia')
      FROM dokumen d CROSS JOIN LATERAL jsonb_array_elements(d.item) x(item)
      LEFT JOIN lajur.kontak k
        ON (k.perusahaan_id,k.id::text)=(d.perusahaan_id,x.item->>'penerima')
      WHERE NOT d.is_posted AND coalesce(x.item->>'penerima','')<>''
    ), orang AS (
      SELECT perusahaan_id,dokumen_id,array_agg(DISTINCT nama ORDER BY nama) nama,
        array_agg(DISTINCT penerima_id) ids
      FROM penerima_baris GROUP BY perusahaan_id,dokumen_id
    ), posisi AS (
      SELECT d.id,d.nomor,d.nomor_fisik,d.tanggal,d.referensi,d.n,d.is_posted,
        d.jadwal_akar_id,d.versi_id,d.ordinal,
        coalesce(s.total,0) total,coalesce(s.dibayar,0) dibayar,coalesce(s.sisa,0) sisa,
        coalesce(o.ids,ARRAY[]::text[]) penerima_ids,
        coalesce(array_to_string(o.nama,', '),'') semua_penerima,
        CASE WHEN cardinality(o.nama)>2
          THEN array_to_string(o.nama[1:2],', ')||' + '||(cardinality(o.nama)-2)::text||' lainnya'
          ELSE coalesce(array_to_string(o.nama,', '),'—') END penerima,
        CASE WHEN NOT d.is_posted THEN 'draf'
          WHEN coalesce(s.sisa,0)=0 THEN 'lunas'
          WHEN coalesce(s.dibayar,0)>0 THEN 'sebagian'
          ELSE 'belum' END status
      FROM dokumen d
      LEFT JOIN item_saldo s ON (s.perusahaan_id,s.dokumen_id)=(d.perusahaan_id,d.id)
      LEFT JOIN orang o ON (o.perusahaan_id,o.dokumen_id)=(d.perusahaan_id,d.id)
    )
    SELECT d.id,d.nomor,d.tanggal,d.referensi,d.n,d.total,d.is_posted,d.penerima,d.dibayar,d.sisa,
      d.jadwal_akar_id,d.versi_id,d.ordinal
    FROM posisi d CROSS JOIN parameter f
    WHERE (f.status='semua' OR d.status=f.status)
      AND (f.jenis='semua' OR (f.jenis='berulang' AND d.jadwal_akar_id IS NOT NULL)
        OR (f.jenis='sekali' AND d.jadwal_akar_id IS NULL))
      AND (f.penerima='' OR f.penerima=ANY(d.penerima_ids))
      AND (strpos(lower(d.nomor),lower(f.q))>0
        OR strpos(lower(d.nomor_fisik),lower(f.q))>0
        OR strpos(lower(d.referensi),lower(f.q))>0
        OR strpos(lower(d.semua_penerima),lower(f.q))>0)
    ORDER BY """ + ORDERS[order] + """
    LIMIT 101 OFFSET %s
    """


def load(conn, q='', status='semua', page=1, *, mulai='', sampai='', penerima='', urut='tanggal_desc', jenis='semua'):
    """Return at most page size + one sentinel, with the original ten fields plus three typed origin fields per row.

    Filters are semua/draf/belum/sebagian/lunas. All restrictions are applied
    before LIMIT; caller owns the read snapshot and slices the extra row
    using the existing pagination controls.
    """
    params = _filters(q, status, page, mulai, sampai, penerima, urut, jenis)
    from . import biaya_berulang58_gate as recurring_gate
    recurring = recurring_gate.installed(conn)
    if recurring and not recurring_gate.ready(conn):
        raise RuntimeError('Metadata Biaya Berulang tidak lengkap.')
    corrected = correction.installed(conn)
    active = removal.active_filter(conn)
    query = _query(corrected=corrected, anchored=partial.installed(conn),
                   reversals=payment_reversal.installed(conn), active_filter=active, order=urut, recurring=recurring)
    return partial.execute(conn, list_sql(query), params).fetchall()

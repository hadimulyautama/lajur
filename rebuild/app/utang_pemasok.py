"""Unified AP projections before paging; GL controls always cover the entire company."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from . import biaya_terutang as legacy,dokumen_biaya_laporan as multibar
PAGE_SIZE=50
SOURCE_LABELS={'biaya_lama':'Biaya terutang lama','biaya':'Biaya multibaris',
               'pembelian':'Pembelian Barang','aset':'Pembelian Aset',
               'aset_lama':'Pembelian Aset terdahulu'}



def asset_sources(conn):
    from . import aset_startup65 as asset,aset_gate62 as gate
    if not asset.installed(conn):return False
    if not gate.ready(conn):raise ValueError('Sumber Utang Pembelian Aset belum terpasang lengkap.')
    return True


def sources(conn,*,payments=None,assets=None):
    from . import pembelian_bayar_gate
    if payments is None:payments=pembelian_bayar_gate.installed(conn)
    if assets is None:assets=asset_sources(conn)
    asset_sql=" UNION ALL SELECT * FROM lajur.posisi_utang_aset65(%s)"if assets else""
    paid="coalesce((SELECT sum(CASE WHEN p.jenis='bayar' THEN p.jumlah::numeric ELSE -p.jumlah::numeric END) FROM lajur.pembayaran_pembelian p WHERE(p.perusahaan_id,p.tagihan_id)=(h.perusahaan_id,h.id) AND p.tanggal<=%s),0)" if payments else '0::numeric'
    old='WITH '+legacy._POSISI+" SELECT id,pemasok_id,nama_pemasok,tanggal,jatuh_tempo,keterangan,jumlah,dibayar,sisa,akun_utang FROM posisi"
    multi=multibar.posisi_sql(conn,paginated=False)
    return """WITH posisi AS(
 SELECT 'biaya_lama'::text modul,x.id,0::integer item,x.pemasok_id,x.nama_pemasok,x.tanggal,x.jatuh_tempo,
 x.keterangan nomor,x.jumlah::numeric jumlah,x.dibayar::numeric dibayar,x.sisa::numeric sisa,x.akun_utang
 FROM("""+old+""")x
 UNION ALL
 SELECT 'biaya',x.dokumen_id,x.urutan,x.penerima_id,x.nama_penerima,j.tanggal,x.jatuh_tempo,
 x.nomor,x.jumlah::numeric,x.dibayar::numeric,x.sisa::numeric,x.akun_utang
 FROM("""+multi+""")x(penerima_id,nama_penerima,dokumen_id,nomor,urutan,jatuh_tempo,akun_utang,jumlah,jurnal_id,dibayar,sisa)
 JOIN lajur.jurnal j ON j.id=x.jurnal_id
 UNION ALL
 SELECT 'pembelian',h.id,0,h.pemasok_id,h.snapshot->'pemasok'->>'nama',h.tanggal,h.jatuh_tempo,
 h.nomor,h.total::numeric,pay.paid,h.total::numeric-pay.paid,h.akun_utang
 FROM lajur.pembelian_barang_stok h CROSS JOIN LATERAL(SELECT """+paid+""" AS paid)pay WHERE h.jenis='masuk' AND h.tanggal<=%s
 AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id) AND z.tanggal<=h.tanggal)
 """+asset_sql+" )"



def control_accounts(conn):
    # Source68 owns the shared historical AP/tax role spine. Tax remains
    # excluded from supplier reconciliation. Older schemas retain the exact
    # former query until the new source is installed by the formal rollout.
    from . import receiving_startup68 as receiving
    footprint=conn.execute(receiving.FOOTPRINT).fetchone()
    if footprint!=(False,):
        if footprint!=(True,)or not receiving.ready(conn):
            raise ValueError('Metadata kontrol Penerimaan/Utang Pemasok belum terverifikasi.')
        return " SELECT kode FROM lajur.akun_kontrol_pemasok68 WHERE peran='utang_pemasok' UNION SELECT akun_utang FROM posisi"
    from . import rekonsiliasi_bank_gate as legacy
    if not legacy.ready(conn):raise ValueError('Metadata sumber Utang Pemasok belum terverifikasi.')
    return """ SELECT kode FROM kelompok UNION SELECT akun_utang FROM posisi
 UNION SELECT akun_lawan FROM lajur.item_dokumen_biaya WHERE mode_bayar='terutang'
 UNION SELECT akun_utang FROM lajur.pembelian_barang_stok
 UNION SELECT akun_utang FROM lajur.biaya_terutang WHERE jurnal_id IS NOT NULL
 UNION SELECT r.kode FROM lajur.kontak c JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(c.perusahaan_id,c.detail->>'akun_utang')
 WHERE 'pemasok'=ANY(c.tipe) AND r.kategori='liabilitas' AND r.saldo_normal='kredit'"""

def report(conn,cutoff,page=1):
    if type(page) is not int or not 1<=page<=100000:raise ValueError('Halaman tidak valid.')
    from . import pembelian_bayar_gate
    payments=pembelian_bayar_gate.installed(conn)
    assets=asset_sources(conn)
    sql=sources(conn,payments=payments,assets=assets);params=(cutoff,)*((4 if payments else 3)+int(assets))
    rows=conn.execute(sql+" SELECT modul,id,item,pemasok_id,nama_pemasok,tanggal,jatuh_tempo,nomor,jumlah,dibayar,sisa,akun_utang FROM posisi WHERE sisa>0 ORDER BY jatuh_tempo NULLS LAST,tanggal,modul,id,item LIMIT %s OFFSET %s",params+(list_size()+1,list_offset(page))).fetchall()
    totals=conn.execute(sql+" SELECT coalesce(sum(sisa),0),coalesce(sum(sisa) FILTER(WHERE jatuh_tempo IS NULL),0),coalesce(sum(sisa) FILTER(WHERE jatuh_tempo<%s),0) FROM posisi WHERE sisa>0",params+(cutoff,)).fetchone()
    suppliers=conn.execute(sql+" SELECT pemasok_id,(array_agg(nama_pemasok ORDER BY tanggal DESC,modul,id,item))[1],sum(sisa) FROM posisi WHERE sisa>0 GROUP BY pemasok_id ORDER BY pemasok_id",params).fetchall()
    control=conn.execute(multibar.partial.read_sql(conn,'WITH RECURSIVE '+sql.removeprefix('WITH ')+""", kelompok(kode) AS(
 SELECT kode FROM lajur.rekening WHERE kode='2100' AND kategori='liabilitas'
 UNION SELECT r.kode FROM lajur.rekening r JOIN kelompok k ON r.induk_kode=k.kode WHERE r.kategori='liabilitas'
 ), kontrol(kode) AS(
"""+control_accounts(conn)+"""
 ), buku AS(
 SELECT b.akun,sum(b.kredit::numeric-b.debit::numeric)nilai FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)
 WHERE j.tanggal<=%s GROUP BY b.akun
 ), pembantu AS(SELECT akun_utang,sum(sisa)nilai FROM posisi GROUP BY akun_utang)
 SELECT k.kode,r.nama,coalesce(b.nilai,0),coalesce(p.nilai,0),coalesce(b.nilai,0)-coalesce(p.nilai,0)
 FROM kontrol k JOIN lajur.rekening r ON r.kode=k.kode LEFT JOIN buku b ON b.akun=k.kode LEFT JOIN pembantu p ON p.akun_utang=k.kode ORDER BY k.kode"""),params+(cutoff,)).fetchall()
    return dict(rows=rows,total=totals[0],undetermined=totals[1],overdue=totals[2],suppliers=suppliers,control=control)


def source_url(module,ident):
    roots={'biaya_lama':'/biaya-terutang/','biaya':'/biaya/dokumen/','pembelian':'/pembelian/tagihan/','aset':'/pembelian-aset/dokumen/','aset_lama':'/pembelian-aset/'}
    return roots[module]+str(ident)

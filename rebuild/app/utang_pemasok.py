"""Unified AP projections before paging; GL controls always cover the entire company."""
from .list_paging import size as list_size,offset as list_offset,sql as list_sql,controls as list_controls
from . import biaya_terutang as legacy,dokumen_biaya_laporan as multibar
PAGE_SIZE=50
SOURCE_LABELS={'biaya_lama':'Biaya terutang lama','biaya':'Biaya multibaris',
               'pembelian':'Pembelian Barang','aset':'Pembelian Aset',
               'aset_lama':'Pembelian Aset terdahulu','pembelian_penerimaan':'Tagihan dari Penerimaan'}

def settlement_sources(conn):
    present=conn.execute("SELECT to_regclass('lajur.dokumen_penyelesaian69')IS NOT NULL OR to_regprocedure('lajur.baca_penyelesaian_pembelian69(text,jsonb)')IS NOT NULL").fetchone()
    if present==(False,):return False
    from . import purchasing_startup69 as spec
    if present!=(True,)or not spec.ready(conn):raise ValueError('Sumber Utang dari Penerimaan belum terverifikasi.')
    return True

def settlement_position_sql(kind):
    if kind not in ('payable_position','credit_position'):raise ValueError('Jenis saldo pemasok tidak tersedia.')
    # The authorized reader owns cutoff/payment semantics. Convert the complete
    # position to rows BEFORE shared supplier totals, GL control and pagination.
    return """SELECT x.document_id id,(x.supplier->>'value')::uuid pemasok_id,
      x.supplier->>'label' nama_pemasok,x.date tanggal,x.due_on jatuh_tempo,x.number nomor,
      x.total_minor::numeric jumlah,(x.total_minor::numeric-x.remaining_minor::numeric)dibayar,
      x.remaining_minor::numeric sisa,x.account akun_utang
      FROM jsonb_to_recordset(lajur.baca_penyelesaian_pembelian69('"""+kind+"""',
       jsonb_build_object('company_id',(SELECT perusahaan_id::text FROM lajur.konteks()),
        'id',NULL,'document_kind',NULL,'account_kind',NULL,'selected',NULL,'q','','page',1,'per_page',20,'as_of',%s::date))->'items')
       AS x(document_id uuid,supplier jsonb,date date,due_on date,number text,total_minor text,remaining_minor text,account text)"""



def asset_sources(conn):
    from . import aset_startup65 as asset,aset_gate62 as gate
    if not asset.installed(conn):return False
    if not gate.ready(conn):raise ValueError('Sumber Utang Pembelian Aset belum terpasang lengkap.')
    return True


def sources(conn,*,payments=None,assets=None,settlements=None,money=None):
    from . import pembelian_bayar_gate
    if payments is None:payments=pembelian_bayar_gate.installed(conn)
    if assets is None:assets=asset_sources(conn)
    if settlements is None:settlements=settlement_sources(conn)
    from . import supplier_money_read71 as supplier_money
    if money is None:money=payments and supplier_money.installed(conn)
    asset_sql=" UNION ALL SELECT * FROM lajur.posisi_utang_aset65(%s)"if assets else""
    settlement_sql=" UNION ALL SELECT 'pembelian_penerimaan',x.id,0,x.pemasok_id,x.nama_pemasok,x.tanggal,x.jatuh_tempo,x.nomor,x.jumlah,x.dibayar,x.sisa,x.akun_utang FROM("+settlement_position_sql('payable_position')+")x"if settlements else""
    paid="coalesce((SELECT sum(CASE WHEN p.jenis='bayar' THEN p.jumlah::numeric ELSE -p.jumlah::numeric END) FROM lajur.pembayaran_pembelian p WHERE(p.perusahaan_id,p.tagihan_id)=(h.perusahaan_id,h.id) AND p.tanggal<=%s),0)" if payments else '0::numeric'
    prefix='WITH '
    if money:
        prefix+='payment_position71 AS MATERIALIZED('+supplier_money.REPORT_POSITION_SQL+'), '
        paid='coalesce((SELECT p.paid FROM payment_position71 p WHERE p.document_id=h.id),0)'
    old='WITH '+legacy._POSISI+" SELECT id,pemasok_id,nama_pemasok,tanggal,jatuh_tempo,keterangan,jumlah,dibayar,sisa,akun_utang FROM posisi"
    multi=multibar.posisi_sql(conn,paginated=False)
    return prefix+"""posisi AS(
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
 """+asset_sql+settlement_sql+" )"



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
    settlements=settlement_sources(conn)
    sql=sources(conn,payments=payments,assets=assets,settlements=settlements);params=(cutoff,)*((4 if payments else 3)+int(assets)+int(settlements))
    # One statement: every figure comes from the same single evaluation of the
    # positions, which is by far the most expensive part of this report.
    found=conn.execute(multibar.partial.read_sql(conn,'WITH RECURSIVE '+sql.removeprefix('WITH ')+""", kelompok(kode) AS(
 SELECT kode FROM lajur.rekening WHERE kode='2100' AND kategori='liabilitas'
 UNION SELECT r.kode FROM lajur.rekening r JOIN kelompok k ON r.induk_kode=k.kode WHERE r.kategori='liabilitas'
 ), kontrol(kode) AS(
"""+control_accounts(conn)+"""
 ), buku AS(
 SELECT b.akun,sum(b.kredit::numeric-b.debit::numeric)nilai FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)
 WHERE j.tanggal<=%s GROUP BY b.akun
 ), pembantu AS(SELECT akun_utang,sum(sisa)nilai FROM posisi GROUP BY akun_utang
 ), halaman AS(
 SELECT modul,id,item,pemasok_id,nama_pemasok,tanggal,jatuh_tempo,nomor,jumlah,dibayar,sisa,akun_utang,
 row_number()OVER(ORDER BY jatuh_tempo NULLS LAST,tanggal,modul,id,item)urut
 FROM posisi WHERE sisa>0 ORDER BY urut LIMIT %s OFFSET %s
 ), pemasok AS(
 SELECT pemasok_id,(array_agg(nama_pemasok ORDER BY tanggal DESC,modul,id,item))[1]nama,sum(sisa)sisa FROM posisi WHERE sisa>0 GROUP BY pemasok_id
 )
 SELECT 'baris'bagian,urut,modul,id,item,pemasok_id,nama_pemasok,tanggal,jatuh_tempo,nomor,jumlah,dibayar,sisa,akun_utang FROM halaman
 UNION ALL
 SELECT 'total',1,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,coalesce(sum(sisa),0),coalesce(sum(sisa) FILTER(WHERE jatuh_tempo IS NULL),0),
 coalesce(sum(sisa) FILTER(WHERE jatuh_tempo<%s),0),NULL FROM posisi WHERE sisa>0
 UNION ALL
 SELECT 'pemasok',row_number()OVER(ORDER BY pemasok_id),NULL,NULL,NULL,pemasok_id,nama,NULL,NULL,NULL,NULL,NULL,sisa,NULL FROM pemasok
 UNION ALL
 SELECT 'kontrol',row_number()OVER(ORDER BY k.kode),NULL,NULL,NULL,NULL,r.nama,NULL,NULL,NULL,
 coalesce(b.nilai,0),coalesce(p.nilai,0),coalesce(b.nilai,0)-coalesce(p.nilai,0),k.kode
 FROM kontrol k JOIN lajur.rekening r ON r.kode=k.kode LEFT JOIN buku b ON b.akun=k.kode LEFT JOIN pembantu p ON p.akun_utang=k.kode
 ORDER BY 1,2"""),params+(cutoff,list_size()+1,list_offset(page),cutoff)).fetchall()
    part=lambda name:[row[2:]for row in found if row[0]==name]
    rows=part('baris');totals=part('total')[0][8:11]
    suppliers=[(row[3],row[4],row[10])for row in part('pemasok')]
    control=[(row[11],row[4],*row[8:11])for row in part('kontrol')]
    return dict(rows=rows,total=totals[0],undetermined=totals[1],overdue=totals[2],suppliers=suppliers,control=control,includes_receipt_invoice=settlements)


def source_url(module,ident):
    roots={'biaya_lama':'/biaya-terutang/','biaya':'/biaya/dokumen/','pembelian':'/pembelian/tagihan/','pembelian_penerimaan':'/pembelian/penyelesaian/dokumen/','aset':'/pembelian-aset/dokumen/','aset_lama':'/pembelian-aset/'}
    return roots[module]+str(ident)

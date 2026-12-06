"""Bounded, tenant-scoped advance receipts; amounts are canonical minor units."""
from .list_paging import size,offset
LATEST=""" FROM lajur.versi_dp_pemesanan45 v JOIN lajur.dp_pemesanan45 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)
 WHERE NOT EXISTS(SELECT FROM lajur.versi_dp_pemesanan45 n WHERE(n.perusahaan_id,n.akar_id)=(v.perusahaan_id,v.akar_id)AND n.revisi>v.revisi)"""
FIELDS='v.akar_id,r.nomor,v.revisi,v.aksi,v.tanggal,v.jumlah_minor,v.referensi,v.snapshot,v.jurnal_id,v.pembalik_id,v.pengguna_id,v.waktu,v.pesanan_id,v.basis_order'
KEYS=('id','nomor','revisi','aksi','tanggal','jumlah_minor','referensi','snapshot','jurnal_id','pembalik_id','pengguna_id','waktu','pesanan_id','order_revisi')
def _record(row):return dict(zip(KEYS,row,strict=True))if row else None

def source(conn,order,ident):
    return _record(conn.execute('SELECT '+FIELDS+LATEST+' AND v.pesanan_id=%s AND v.akar_id=%s',(order,ident)).fetchone())

def version(conn,order,ident,rev):
    return _record(conn.execute('SELECT '+FIELDS+' FROM lajur.versi_dp_pemesanan45 v JOIN lajur.dp_pemesanan45 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)WHERE v.pesanan_id=%s AND v.akar_id=%s AND v.revisi=%s',(order,ident,rev)).fetchone())

def listing(conn,order,page=1):
    return [_record(row)for row in conn.execute('SELECT '+FIELDS+LATEST+' AND v.pesanan_id=%s ORDER BY r.tahun DESC,r.urutan DESC LIMIT %s OFFSET %s',(order,size()+1,offset(page))).fetchall()]

def summary(conn,order):
    paid=conn.execute('SELECT coalesce(sum(v.jumlah_minor),0)'+LATEST+' AND v.pesanan_id=%s',(order['id'],)).fetchone()[0]
    return dict(total_dp_minor=paid,sisa_minor=order['snapshot']['total_minor']-paid)

def history(conn,order,ident,page=1):
    return [_record(row)for row in conn.execute('SELECT '+FIELDS+' FROM lajur.versi_dp_pemesanan45 v JOIN lajur.dp_pemesanan45 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)WHERE v.pesanan_id=%s AND v.akar_id=%s ORDER BY v.revisi DESC LIMIT %s OFFSET %s',(order,ident,size()+1,offset(page))).fetchall()]

def receipt(conn,order,key,actor):
    row=conn.execute('SELECT akar_id,id,revisi,payload FROM lajur.versi_dp_pemesanan45 WHERE pesanan_id=%s AND permintaan_id=%s AND pengguna_id=%s',(order,key,actor)).fetchone()
    return dict(zip(('id','event','revisi','payload'),row,strict=True))if row else None

def options(conn,values=None):
    # Explicit mapping. Neither a tax liability nor a cash account is defaulted
    # from a name, conventional code, or an unrelated supplier balance.
    from .kas_bank import KELOMPOK
    rows=conn.execute(KELOMPOK+"""SELECT r.kode,r.nama,r.kategori,r.saldo_normal,
 (r.kode<>'1100'AND r.kode IN(SELECT kode FROM kas)AND r.kategori='aset'AND r.saldo_normal='debit'),
 EXISTS(SELECT FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
 WHERE v.perusahaan_id=r.perusahaan_id AND p.arah='jual'AND v.akun=r.kode)
 FROM lajur.rekening r WHERE r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening n WHERE n.perusahaan_id=r.perusahaan_id AND n.induk_kode=r.kode AND n.aktif)
 ORDER BY r.kode LIMIT 5001""").fetchall()
    if len(rows)>5000:
        from .dp_pemesanan import Invalid
        raise Invalid('rekening','Daftar akun terlalu besar; pencarian akun diperlukan sebelum menerima DP.')
    return dict(rekening=[dict(value=c,label=c+' · '+n)for c,n,cat,normal,cash,tax in rows if cash],
                uang_muka=[dict(value=c,label=c+' · '+n)for c,n,cat,normal,cash,tax in rows if cat=='liabilitas'and normal=='kredit'and not tax])

def editable(conn,record):
    if record['aksi']=='hapus':return 'DP sudah dihapus; riwayat tetap tersedia.'
    # Periods remain private. The existing public preview checks date, accounts,
    # source and authority as one read-only business operation; no broader GRANT.
    import psycopg
    from psycopg.types.json import Jsonb
    try:
        with conn.transaction():
            conn.execute("SELECT lajur.pratinjau_dp_pemesanan45(%s,(SELECT max(revisi)FROM lajur.versi_pemesanan44 WHERE akar_id=%s),%s,%s,'ubah',%s)",
                (record['pesanan_id'],record['pesanan_id'],record['id'],record['revisi'],Jsonb(record['snapshot']['isian']))).fetchone()
    except(psycopg.errors.InvalidParameterValue,psycopg.errors.TooManyRows)as exc:
        return exc.diag.message_primary or'DP belum dapat diubah atau dihapus pada keadaan sekarang.'
    return ''


def journal_names(conn,records):
    from .nomor_jurnal import labels
    names=labels(conn,[r[key]for r in records for key in('jurnal_id','pembalik_id')if r.get(key)])
    for r in records:
        for key in('jurnal_id','pembalik_id'):
            if r.get(key):r[key+'_nomor']=names.get(r[key],'Jurnal')

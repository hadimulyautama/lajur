"""Bounded company quote reads; canonical snapshots stay in PostgreSQL."""
from uuid import UUID
from . import pemesanan as domain
from .list_paging import size,offset
from .tampilan_tanggal import tanggal_tampil

LATEST=""" FROM lajur.versi_pemesanan44 v JOIN lajur.pemesanan44 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)
 WHERE NOT EXISTS(SELECT FROM lajur.versi_pemesanan44 later WHERE(later.perusahaan_id,later.akar_id)=(v.perusahaan_id,v.akar_id)AND later.revisi>v.revisi)"""
FIELDS='v.akar_id,r.nomor,v.revisi,v.status,v.snapshot,v.waktu,v.pengguna_id'
KEYS=('id','nomor','revisi','status','snapshot','waktu','pengguna_id')
def record(row):return dict(zip(KEYS,row,strict=True))if row else None

def source(conn,ident):
    return record(conn.execute('SELECT '+FIELDS+LATEST+' AND v.akar_id=%s',(ident,)).fetchone())

def version(conn,ident,revision):
    return record(conn.execute('SELECT '+FIELDS+' FROM lajur.versi_pemesanan44 v JOIN lajur.pemesanan44 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id) WHERE v.akar_id=%s AND v.revisi=%s',(ident,revision)).fetchone())

def listing(conn,page,query='',status=''):
    if type(query)is not str or len(query)>160 or status not in ('',*domain.STATES,'dihapus'):
        raise domain.Invalid('filter','Filter Pemesanan tidak sah.')
    filters="""
      AND (%s='' OR v.status=%s)
      AND (%s<>'' OR v.status<>'dihapus')
      AND (
        strpos(lower(r.nomor),lower(%s))>0
        OR strpos(lower(v.snapshot->'pelanggan'->>'nama'),lower(%s))>0
        OR strpos(lower(v.snapshot->'isian'->>'referensi'),lower(%s))>0
      )
      ORDER BY v.tanggal DESC,r.tahun DESC,r.urutan DESC
      LIMIT %s OFFSET %s
    """
    rows=conn.execute('SELECT '+FIELDS+LATEST+filters,
        (status,status,status,query,query,query,size()+1,offset(page))).fetchall()
    return [record(row)for row in rows]

def history(conn,ident,page=1):
    rows=conn.execute('SELECT id,revisi,aksi,status,waktu,pengguna_id FROM lajur.versi_pemesanan44 WHERE akar_id=%s ORDER BY revisi DESC LIMIT %s OFFSET %s',(ident,size()+1,offset(page))).fetchall()
    return [dict(zip(('id','revisi','aksi','status','waktu','pengguna_id'),row,strict=True))for row in rows]

def receipt(conn,key,actor):
    row=conn.execute('SELECT akar_id,id,revisi,payload FROM lajur.versi_pemesanan44 WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)).fetchone()
    return dict(zip(('id','event','revisi','payload'),row,strict=True))if row else None


# The same masters, options and limits as commercial quotes.
from .penawaran_read import choices,options as commercial_options

def options(conn,values):
    if values.get('asal_penawaran'):
        row=conn.execute('SELECT v.akar_id,v.revisi,v.id,r.nomor FROM lajur.versi_penawaran43 v JOIN lajur.penawaran43 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id) WHERE v.id=%s',(UUID(values['asal_penawaran']),)).fetchone()
        if row:values['sumber']=dict(zip(('akar','revisi','id','nomor'),row,strict=True))
    return commercial_options(conn,values)

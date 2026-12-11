"""Bounded company quote reads; canonical snapshots stay in PostgreSQL."""
from .choice_paging import PAGE_SIZE as CHOICE_SIZE,choice_page
from uuid import UUID
from . import penawaran as domain
from .list_paging import size,offset
from .tampilan_tanggal import tanggal_tampil

LATEST=""" FROM lajur.versi_penawaran43 v JOIN lajur.penawaran43 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id)
 WHERE NOT EXISTS(SELECT FROM lajur.versi_penawaran43 later WHERE(later.perusahaan_id,later.akar_id)=(v.perusahaan_id,v.akar_id)AND later.revisi>v.revisi)"""
FIELDS='v.akar_id,r.nomor,v.revisi,v.status,v.snapshot,v.waktu,v.pengguna_id'
KEYS=('id','nomor','revisi','status','snapshot','waktu','pengguna_id')
def record(row):return dict(zip(KEYS,row,strict=True))if row else None

def source(conn,ident):
    return record(conn.execute('SELECT '+FIELDS+LATEST+' AND v.akar_id=%s',(ident,)).fetchone())

def version(conn,ident,revision):
    return record(conn.execute('SELECT '+FIELDS+' FROM lajur.versi_penawaran43 v JOIN lajur.penawaran43 r ON(r.perusahaan_id,r.id)=(v.perusahaan_id,v.akar_id) WHERE v.akar_id=%s AND v.revisi=%s',(ident,revision)).fetchone())

def listing(conn,page,query='',status=''):
    if type(query)is not str or len(query)>160 or status not in ('',*domain.STATES,'dihapus'):
        raise domain.Invalid('filter','Filter Penawaran tidak sah.')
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
    rows=conn.execute('SELECT id,revisi,aksi,status,waktu,pengguna_id FROM lajur.versi_penawaran43 WHERE akar_id=%s ORDER BY revisi DESC LIMIT %s OFFSET %s',(ident,size()+1,offset(page))).fetchall()
    return [dict(zip(('id','revisi','aksi','status','waktu','pengguna_id'),row,strict=True))for row in rows]

def receipt(conn,key,actor):
    row=conn.execute('SELECT akar_id,id,revisi,payload FROM lajur.versi_penawaran43 WHERE permintaan_id=%s AND pengguna_id=%s',(key,actor)).fetchone()
    return dict(zip(('id','event','revisi','payload'),row,strict=True))if row else None

def choices(conn,kind,query='',selected=(),page=1,*,bounded=False):
    if len(query)>160 or not 1<=page<=100000 or len(selected)>40:
        raise domain.Invalid('pilihan','Pencarian tidak sah.')
    ids=[UUID(str(x))for x in selected if x]
    if kind=='pelanggan':
        statement="SELECT id,nama,aktif FROM lajur.kontak WHERE 'pelanggan'=ANY(tipe) AND "
        rows=conn.execute(statement+"aktif AND strpos(lower(nama),lower(%s))>0 ORDER BY lower(nama),id LIMIT 21 OFFSET %s",(query,(page-1)*CHOICE_SIZE)).fetchall()
        exact=conn.execute(statement+'id=ANY(%s::uuid[])',(ids,)).fetchall()if ids else []
        def display(r):return dict(value=str(r[0]),label=r[1]+(' · Diarsipkan'if not r[2]else''))
    elif kind=='produk':
        statement="""SELECT p.id,p.sku,p.nama,p.revisi,p.dasar,p.jual,p.deskripsi,p.aktif,
         (SELECT jsonb_agg(jsonb_build_object('value',s.kode,'label',s.nama)ORDER BY s.kode) FROM lajur.satuan s
         WHERE s.perusahaan_id=p.perusahaan_id AND(s.kode=p.dasar OR EXISTS(SELECT FROM lajur.konversi_satuan k WHERE(k.perusahaan_id,k.produk_id,k.satuan)=(p.perusahaan_id,p.id,s.kode))))
         FROM lajur.produk p WHERE p.dijual AND """
        rows=conn.execute(statement+"p.aktif AND(strpos(lower(p.nama),lower(%s))>0 OR strpos(lower(p.sku),lower(%s))>0)ORDER BY lower(p.nama),p.id LIMIT 21 OFFSET %s",(query,query,(page-1)*CHOICE_SIZE)).fetchall()
        exact=conn.execute(statement+'p.id=ANY(%s::uuid[])',(ids,)).fetchall()if ids else []
        def display(r):return dict(value=str(r[0]),label=r[1]+' · '+r[2]+(' · Diarsipkan'if not r[7]else''),data=dict(id=str(r[0]),revisi=str(r[3]),dasar=r[4],jual=str(r[5])if r[5]is not None else'',deskripsi=r[6],satuan=r[8]or[]))
    elif kind=='ppn':
        statement="""SELECT v.id,p.kode,p.nama,v.tarif,v.mulai,v.sampai,p.aktif,v.perlakuan FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id) WHERE p.arah='jual' AND v.perlakuan IN('terutang','nol') AND v.metode IN('umum','nilai_lain') AND """
        rows=conn.execute(statement+"p.aktif AND(strpos(lower(p.nama),lower(%s))>0 OR strpos(lower(p.kode),lower(%s))>0)ORDER BY p.kode,v.mulai DESC,v.id LIMIT 21 OFFSET %s",(query,query,(page-1)*CHOICE_SIZE)).fetchall()
        exact=conn.execute(statement+'v.id=ANY(%s::uuid[])',(ids,)).fetchall()if ids else []
        def display(r):return dict(value=str(r[0]),label=r[1]+' · '+r[2]+' · '+(str(r[3])+'%'if r[3]is not None else r[7])+' · '+tanggal_tampil(r[4])+(' · Diarsipkan'if not r[6]else''))
    else:raise domain.Invalid('pilihan','Jenis pilihan tidak tersedia.')
    return choice_page([display(r) for r in rows[:CHOICE_SIZE]],[display(r) for r in exact],
                       page=page,more=len(rows)>CHOICE_SIZE,bounded=bounded)

def options(conn,values):
    raw=values['raw'];items=raw.get('item',[])
    def ids(values):
        result=[]
        for value in values:
            try:result.append(UUID(str(value)))
            except(ValueError,TypeError,AttributeError):pass
        return result
    return dict(pelanggan=choices(conn,'pelanggan',selected=ids([raw.get('pelanggan')])),produk=choices(conn,'produk',selected=ids([x.get('produk')for x in items])),ppn=choices(conn,'ppn',selected=ids([x.get('versi_ppn')for x in items])))

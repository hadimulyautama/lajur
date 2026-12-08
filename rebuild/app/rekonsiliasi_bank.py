"""Read-only evidence projection. Draft engine7; no feature flag or write on GET.

A zero allocation does not establish that historical journal rows were reviewed.
Manual bank evidence and previous cancellation are explicit evidence of scope.
"""
from . import kas_bank,rekonsiliasi_bank_sumber as source

STATUSES={'semua':'Semua','belum_diverifikasi':'Belum diverifikasi','belum_cocok':'Belum cocok','sebagian':'Sebagian cocok','cocok':'Sudah cocok','perlu_tinjau':'Perlu tinjau sumber','diganti':'Bukti diganti','dibatalkan':'Bukti dibatalkan'}
ACTIVE="NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa e WHERE(e.perusahaan_id,e.cocok_id,e.aksi)=(x.perusahaan_id,x.cocok_id,'batal'))"
BANK_SQL="""SELECT s.id,s.tanggal,s.deskripsi,s.referensi,s.jumlah_minor,s.dibuat_pada,
 COALESCE(a.jumlah,0)teralokasi,true terbukti,NULL::uuid jurnal_id,NULL::integer urutan,s.nomor nomor_bukti,e.asal_id IS NULL bukti_aktif,
 jsonb_build_object('aksi',e.aksi,'alasan',e.alasan,'pengganti',e.pengganti_id,'asal',(SELECT o.asal_id FROM lajur.kas_bank_bukti_peristiwa o WHERE(o.perusahaan_id,o.pengganti_id)=(s.perusahaan_id,s.id)),'waktu',e.dibuat_pada,'prinsipal',e.prinsipal,'pengguna',e.pengguna_id)bukti_jejak
 FROM lajur.kas_bank_baris_bank s
 LEFT JOIN lajur.kas_bank_bukti_peristiwa e ON(e.perusahaan_id,e.asal_id)=(s.perusahaan_id,s.id)
 LEFT JOIN LATERAL(SELECT sum(x.jumlah_minor)jumlah FROM lajur.kas_bank_alokasi x
 WHERE(x.perusahaan_id,x.baris_bank_id)=(s.perusahaan_id,s.id)AND "+ACTIVE+" )a ON true
 WHERE s.akun=%(akun)s""".replace('"+ACTIVE+"',ACTIVE)
JOURNAL_SQL="""SELECT j.id,j.tanggal,j.keterangan deskripsi,''::text referensi,b.debit-b.kredit jumlah_minor,j.diposting_pada dibuat_pada,
 COALESCE(a.jumlah,0)teralokasi,EXISTS(SELECT FROM lajur.kas_bank_alokasi x WHERE(x.perusahaan_id,x.jurnal_id,x.urutan)=(b.perusahaan_id,b.jurnal_id,b.urutan))terbukti,
 j.id jurnal_id,b.urutan,n.nomor nomor_bukti,true bukti_aktif,NULL::jsonb bukti_jejak
 FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)
 LEFT JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id)
 LEFT JOIN LATERAL(SELECT sum(x.jumlah_minor)jumlah FROM lajur.kas_bank_alokasi x
 WHERE(x.perusahaan_id,x.jurnal_id,x.urutan)=(b.perusahaan_id,b.jurnal_id,b.urutan)AND "+ACTIVE+" )a ON true
 WHERE b.akun=%(akun)s""".replace('"+ACTIVE+"',ACTIVE)
STATE_SQL="""CASE WHEN teralokasi=abs(jumlah_minor)THEN'cocok'WHEN teralokasi>0 THEN'sebagian'
 WHEN terbukti THEN'belum_cocok'ELSE'belum_diverifikasi'END"""
FIELDS='id,tanggal,deskripsi,referensi,jumlah_minor,dibuat_pada,teralokasi,terbukti,jurnal_id,urutan,nomor_bukti,bukti_aktif,bukti_jejak,status'
def state(amount,allocated,evidence):
    if type(amount)is not int or type(allocated)is not int or not amount or not 0<=allocated<=abs(amount):
        raise ValueError('Alokasi bukti tidak konsisten.')
    return 'cocok'if allocated==abs(amount)else'sebagian'if allocated else'belum_cocok'if evidence else'belum_diverifikasi'

def require_snapshot(conn):
    if conn.execute("SELECT current_setting('transaction_isolation')='repeatable read'AND current_setting('transaction_read_only')='on'").fetchone()!=(True,):
        raise ValueError('Baca bukti dalam satu snapshot READ ONLY REPEATABLE READ.')

def read(conn,account,*,side='bank',status='semua',page=1,size=20):
    if side not in('bank','jurnal')or status not in STATUSES or type(page)is not int or not 1<=page<=100000 or size not in(10,20,50,100):
        raise ValueError('Filter/paginasi bukti tidak sah.')
    require_snapshot(conn)
    conn.execute("SET LOCAL statement_timeout='3s'")
    row=conn.execute(kas_bank.KELOMPOK+"SELECT r.kode,r.nama,r.aktif FROM lajur.rekening r WHERE r.kode=%s AND r.kode IN(SELECT kode FROM kas)",(account,)).fetchone()
    if not row:raise ValueError('Akun tidak tersedia pada perusahaan ini.')
    version=conn.execute('SELECT revisi FROM lajur.kas_bank_revisi WHERE akun=%s',(account,)).fetchone()
    base=BANK_SQL if side=='bank'else JOURNAL_SQL
    source_query,source_complete=source.query(conn)
    base="""SELECT v.*,coalesce(r.relasi,'[]'::jsonb)relasi_sumber,coalesce(r.dikoreksi,false)dikoreksi FROM("""+base+""")v LEFT JOIN LATERAL(SELECT jsonb_agg(jsonb_build_object('asal',r.asal,'pembalik',r.pembalik,'pengganti',r.pengganti,'keluarga',r.keluarga,'peran',CASE WHEN v.jurnal_id IS NULL THEN'sumber pasangan'WHEN r.asal=v.jurnal_id THEN'asal'WHEN r.pembalik=v.jurnal_id THEN'pembalik'ELSE'pengganti'END)ORDER BY r.asal,r.pembalik)relasi,bool_or(r.asal=v.jurnal_id OR(v.jurnal_id IS NULL AND EXISTS(SELECT FROM lajur.kas_bank_alokasi x WHERE x.baris_bank_id=v.id AND """+ACTIVE+""" AND x.jurnal_id=r.asal)))dikoreksi FROM("""+source_query+""")r WHERE v.jurnal_id IN(r.asal,r.pembalik,r.pengganti)OR(v.jurnal_id IS NULL AND EXISTS(SELECT FROM lajur.kas_bank_alokasi x WHERE x.baris_bank_id=v.id AND """+ACTIVE+""" AND x.jurnal_id IN(r.asal,r.pembalik,r.pengganti))))r ON true"""
    params=dict(akun=account,status=status,limit=size+1,offset=(page-1)*size)
    q='WITH raw AS('+base+'), classified AS(SELECT *,CASE WHEN NOT bukti_aktif THEN CASE WHEN bukti_jejak->>\'aksi\'=\'koreksi\'THEN\'diganti\'ELSE\'dibatalkan\'END WHEN dikoreksi AND teralokasi>0 THEN\'perlu_tinjau\'ELSE '+STATE_SQL+' END status FROM raw)SELECT * FROM classified WHERE(%(status)s=\'semua\'OR status=%(status)s)ORDER BY tanggal DESC,dibuat_pada DESC,id,urutan LIMIT %(limit)s OFFSET %(offset)s'
    rows=[dict(zip((FIELDS.replace(',status',',relasi_sumber,dikoreksi,status')).split(','),r,strict=True))for r in conn.execute(q,params)]
    for r in rows:
        for f in('jumlah_minor','teralokasi'):r[f]=int(r[f])
        r['status_alokasi']=state(r['jumlah_minor'],r['teralokasi'],r['terbukti'])
        r['cakupan_sumber']=source_complete
        if (('diganti'if r['bukti_jejak']['aksi']=='koreksi'else'dibatalkan')if not r['bukti_aktif']else'perlu_tinjau'if r['dikoreksi']and r['teralokasi']>0 else r['status_alokasi'])!=r['status']:raise ValueError('Status bukti tidak konsisten.')
        r['sisa']=abs(r['jumlah_minor'])-r['teralokasi']if r['bukti_aktif']else 0
    return dict(akun=row[0],nama=row[1],aktif=row[2],revisi=version[0]if version else 0,side=side,status=status,page=page,size=size,more=len(rows)>size,rows=rows[:size])

def history(conn,account,*,page=1,size=20):
    if type(page)is not int or not 1<=page<=100000 or size not in(10,20,50,100):raise ValueError('Halaman jejak tidak sah.')
    require_snapshot(conn)
    q="""SELECT e.cocok_id,g.nomor,e.versi,e.aksi,e.alasan,e.dibuat_pada,e.pengguna_id,e.prinsipal,
    NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa cancelled WHERE(cancelled.perusahaan_id,cancelled.cocok_id,cancelled.aksi)=(e.perusahaan_id,e.cocok_id,'batal'))aktif,
    (SELECT sum(x.jumlah_minor)FROM lajur.kas_bank_alokasi x WHERE(x.perusahaan_id,x.cocok_id)=(e.perusahaan_id,e.cocok_id))jumlah_minor,
    (SELECT jsonb_agg(jsonb_build_object('referensi_bank',s.referensi,'baris_bank',x.baris_bank_id,'jurnal',x.jurnal_id,'urutan',x.urutan,'deskripsi_jurnal',j.keterangan,'jumlah_minor',x.jumlah_minor)ORDER BY s.tanggal,s.id,x.jurnal_id,x.urutan)
     FROM lajur.kas_bank_alokasi x JOIN lajur.kas_bank_baris_bank s ON(s.perusahaan_id,s.id)=(x.perusahaan_id,x.baris_bank_id)
     JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(x.perusahaan_id,x.jurnal_id)WHERE(x.perusahaan_id,x.cocok_id)=(e.perusahaan_id,e.cocok_id))pasangan
    FROM lajur.kas_bank_peristiwa e JOIN lajur.kas_bank_cocok g ON(g.perusahaan_id,g.id)=(e.perusahaan_id,e.cocok_id)
    WHERE g.akun=%s ORDER BY e.dibuat_pada DESC,e.cocok_id,e.versi DESC LIMIT %s OFFSET %s"""
    rows=[dict(zip(('id','nomor','versi','aksi','alasan','waktu','pengguna','prinsipal','aktif','jumlah_minor','pasangan'),r,strict=True))for r in conn.execute(q,(account,size+1,(page-1)*size))]
    from uuid import UUID
    journals={UUID(p['jurnal'])for row in rows for p in row.get('pasangan')or()}
    relations,complete=source.links(conn,journals)
    for row in rows:
        for p in row.get('pasangan')or():
            p['relasi_sumber']=relations.get(UUID(p['jurnal']),[]);p['cakupan_sumber']=complete
    return rows


def statement(conn,account,ident):
    require_snapshot(conn)
    context=read(conn,account,size=10)
    columns=FIELDS.replace(',status','').split(',')
    row=conn.execute(BANK_SQL+' AND s.id=%(id)s',dict(akun=account,id=ident)).fetchone()
    if not row:raise ValueError('Bukti bank tidak tersedia pada rekening/perusahaan ini.')
    data=dict(zip(columns,row,strict=True))
    creator=conn.execute('SELECT pengguna_id,prinsipal,prinsipal_oid FROM lajur.kas_bank_baris_bank WHERE akun=%s AND id=%s',(account,ident)).fetchone()
    if not creator:raise ValueError('Jejak pembuatan bukti tidak tersedia.')
    data.update(pembuat=str(creator[0]),pembuat_prinsipal=creator[1],pembuat_role_oid=creator[2])
    data['jumlah_minor']=int(data['jumlah_minor']);data['teralokasi']=int(data['teralokasi'])
    data['sisa']=abs(data['jumlah_minor'])-data['teralokasi']if data['bukti_aktif']else 0
    data['revisi']=context['revisi'];data['akun']=account;data['rekening_aktif']=context['aktif']
    journals={x[0]for x in conn.execute('SELECT DISTINCT x.jurnal_id FROM lajur.kas_bank_alokasi x WHERE x.baris_bank_id=%s AND '+ACTIVE,(ident,))}
    relations,complete=source.links(conn,journals)
    data['relasi_sumber']=[p for items in relations.values()for p in items];data['cakupan_sumber']=complete
    data['perlu_tinjau']=any(p['peran']=='asal'for p in data['relasi_sumber'])
    return data


def movement_statuses(conn,keys):
    """Only the displayed movement window, in the same tenant snapshot."""
    require_snapshot(conn)
    if not keys:return {}
    if len(keys)>100:raise ValueError('Jendela mutasi terlalu besar.')
    ids=[k[0]for k in keys];ordinals=[k[1]for k in keys]
    q="""SELECT b.jurnal_id,b.urutan,b.debit-b.kredit,
    COALESCE(sum(x.jumlah_minor)FILTER(WHERE """+ACTIVE+"""),0),count(x.cocok_id)>0
    FROM lajur.baris_jurnal b JOIN unnest(%s::uuid[],%s::integer[])w(id,ordinal)
    ON(b.jurnal_id,b.urutan)=(w.id,w.ordinal)
    LEFT JOIN lajur.kas_bank_alokasi x ON(x.perusahaan_id,x.jurnal_id,x.urutan)=(b.perusahaan_id,b.jurnal_id,b.urutan)
    GROUP BY b.jurnal_id,b.urutan,b.debit,b.kredit"""
    relations,_=source.links(conn,set(ids));result={}
    for ident,ordinal,amount,used,seen in conn.execute(q,(ids,ordinals)):
        result[ident,ordinal]='perlu_tinjau'if used and any(r['peran']=='asal'for r in relations.get(ident,[]))else state(int(amount),int(used),seen)
    return result

"""Read-only evidence projection. Draft engine7; no feature flag or write on GET.

A zero allocation does not establish that historical journal rows were reviewed.
Manual bank evidence and previous cancellation are explicit evidence of scope.
"""
from . import kas_bank

STATUSES={'semua':'Semua','belum_diverifikasi':'Belum diverifikasi','belum_cocok':'Belum cocok','sebagian':'Sebagian cocok','cocok':'Sudah cocok'}
ACTIVE="NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa e WHERE(e.perusahaan_id,e.cocok_id,e.aksi)=(x.perusahaan_id,x.cocok_id,'batal'))"
BANK_SQL="""SELECT s.id,s.tanggal,s.deskripsi,s.referensi,s.jumlah_minor,s.dibuat_pada,
 COALESCE(a.jumlah,0)teralokasi,true terbukti,NULL::uuid jurnal_id,NULL::integer urutan
 FROM lajur.kas_bank_baris_bank s
 LEFT JOIN LATERAL(SELECT sum(x.jumlah_minor)jumlah FROM lajur.kas_bank_alokasi x
 WHERE(x.perusahaan_id,x.baris_bank_id)=(s.perusahaan_id,s.id)AND "+ACTIVE+" )a ON true
 WHERE s.akun=%(akun)s""".replace('"+ACTIVE+"',ACTIVE)
JOURNAL_SQL="""SELECT j.id,j.tanggal,j.keterangan deskripsi,''::text referensi,b.debit-b.kredit jumlah_minor,j.diposting_pada dibuat_pada,
 COALESCE(a.jumlah,0)teralokasi,EXISTS(SELECT FROM lajur.kas_bank_alokasi x WHERE(x.perusahaan_id,x.jurnal_id,x.urutan)=(b.perusahaan_id,b.jurnal_id,b.urutan))terbukti,
 j.id jurnal_id,b.urutan
 FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id)
 LEFT JOIN LATERAL(SELECT sum(x.jumlah_minor)jumlah FROM lajur.kas_bank_alokasi x
 WHERE(x.perusahaan_id,x.jurnal_id,x.urutan)=(b.perusahaan_id,b.jurnal_id,b.urutan)AND "+ACTIVE+" )a ON true
 WHERE b.akun=%(akun)s""".replace('"+ACTIVE+"',ACTIVE)
STATE_SQL="""CASE WHEN teralokasi=abs(jumlah_minor)THEN'cocok'WHEN teralokasi>0 THEN'sebagian'
 WHEN terbukti THEN'belum_cocok'ELSE'belum_diverifikasi'END"""
FIELDS='id,tanggal,deskripsi,referensi,jumlah_minor,dibuat_pada,teralokasi,terbukti,jurnal_id,urutan,status'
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
    params=dict(akun=account,status=status,limit=size+1,offset=(page-1)*size)
    q='WITH raw AS('+base+'), classified AS(SELECT *,'+STATE_SQL+' status FROM raw)SELECT * FROM classified WHERE(%(status)s=\'semua\'OR status=%(status)s)ORDER BY tanggal DESC,dibuat_pada DESC,id,urutan LIMIT %(limit)s OFFSET %(offset)s'
    rows=[dict(zip(FIELDS.split(','),r,strict=True))for r in conn.execute(q,params)]
    for r in rows:
        for f in('jumlah_minor','teralokasi'):r[f]=int(r[f])
        if state(r['jumlah_minor'],r['teralokasi'],r['terbukti'])!=r['status']:raise ValueError('Status bukti tidak konsisten.')
        r['sisa']=abs(r['jumlah_minor'])-r['teralokasi']
    return dict(akun=row[0],nama=row[1],aktif=row[2],revisi=version[0]if version else 0,side=side,status=status,page=page,size=size,more=len(rows)>size,rows=rows[:size])

def history(conn,account,*,page=1,size=20):
    if type(page)is not int or not 1<=page<=100000 or size not in(10,20,50,100):raise ValueError('Halaman jejak tidak sah.')
    require_snapshot(conn)
    q="""SELECT e.cocok_id,e.versi,e.aksi,e.alasan,e.dibuat_pada,e.pengguna_id,e.prinsipal,
    NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa cancelled WHERE(cancelled.perusahaan_id,cancelled.cocok_id,cancelled.aksi)=(e.perusahaan_id,e.cocok_id,'batal'))aktif,
    (SELECT sum(x.jumlah_minor)FROM lajur.kas_bank_alokasi x WHERE(x.perusahaan_id,x.cocok_id)=(e.perusahaan_id,e.cocok_id))jumlah_minor,
    (SELECT jsonb_agg(jsonb_build_object('referensi_bank',s.referensi,'baris_bank',x.baris_bank_id,'jurnal',x.jurnal_id,'urutan',x.urutan,'deskripsi_jurnal',j.keterangan,'jumlah_minor',x.jumlah_minor)ORDER BY s.tanggal,s.id,x.jurnal_id,x.urutan)
     FROM lajur.kas_bank_alokasi x JOIN lajur.kas_bank_baris_bank s ON(s.perusahaan_id,s.id)=(x.perusahaan_id,x.baris_bank_id)
     JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(x.perusahaan_id,x.jurnal_id)WHERE(x.perusahaan_id,x.cocok_id)=(e.perusahaan_id,e.cocok_id))pasangan
    FROM lajur.kas_bank_peristiwa e JOIN lajur.kas_bank_cocok g ON(g.perusahaan_id,g.id)=(e.perusahaan_id,e.cocok_id)
    WHERE g.akun=%s ORDER BY e.dibuat_pada DESC,e.cocok_id,e.versi DESC LIMIT %s OFFSET %s"""
    return[dict(zip(('id','versi','aksi','alasan','waktu','pengguna','prinsipal','aktif','jumlah_minor','pasangan'),r,strict=True))for r in conn.execute(q,(account,size+1,(page-1)*size))]

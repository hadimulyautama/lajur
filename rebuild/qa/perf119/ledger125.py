"""Delta ledger proof; canonical public writers, original SQL and independent numbers."""
import hashlib,json
from uuid import uuid4
from datetime import timedelta
from psycopg.types.json import Jsonb
BASELINE_SQL="\nWITH activity AS (\n SELECT b.akun,j.id,j.tanggal,j.diposting_pada,b.urutan,b.debit,b.kredit,\n COALESCE(NULLIF(m.baris->(b.urutan-1)->>'deskripsi',''),\n          NULLIF(prev.baris->(b.urutan-1)->>'deskripsi',''),j.keterangan) AS deskripsi,\n row_number() OVER w AS nomor_baris,\n sum(b.debit::numeric-b.kredit::numeric) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS mutasi_berjalan,\n count(*) OVER(PARTITION BY b.akun) AS jumlah_baris\n FROM lajur.jurnal j JOIN lajur.baris_jurnal b\n ON (b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)\n LEFT JOIN lajur.jurnal_manual m ON (m.perusahaan_id,m.jurnal_id)=(j.perusahaan_id,j.id)\n LEFT JOIN lajur.jurnal_manual rev ON (rev.perusahaan_id,rev.pembalik_id)=(j.perusahaan_id,j.id)\n LEFT JOIN lajur.jurnal_manual prev ON (prev.perusahaan_id,prev.id)=(rev.perusahaan_id,rev.asal_id)\n WHERE j.tanggal BETWEEN %(start)s AND %(end)s AND b.akun=ANY(%(codes)s::text[])\n WINDOW w AS(PARTITION BY b.akun ORDER BY j.tanggal,j.diposting_pada,j.id,b.urutan)\n)\nSELECT * FROM activity\nWHERE nomor_baris>(CASE WHEN akun=%(detail)s THEN %(offset)s ELSE 0 END)\n AND nomor_baris<=(CASE WHEN akun=%(detail)s THEN %(offset)s ELSE 0 END)+%(limit)s\nORDER BY akun,nomor_baris\n"
def parity(ctx,candidate,*,skip_parity=False,skip_oracle=False):
 assert candidate!=BASELINE_SQL,'Default image did not load candidate SQL'
 from app import buku_besar as d
 assert hashlib.sha256(BASELINE_SQL.encode()).hexdigest()=='d9e4358f0df4c3fe2c99899106e72ff2c139dd896d9ee44d49033210dfdb8fca'
 cases=[];check=lambda name,ok:cases.append(name)if ok else(_ for _ in()).throw(AssertionError(name))
 for role in(() if skip_parity else('lajur_pilot_a','lajur_pilot_b')):
  with ctx['connect'](role)as c:
   c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
   total=c.execute("SELECT count(*)FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)WHERE j.tanggal BETWEEN %s AND %s AND b.akun='1110'",(ctx['start'],ctx['end'])).fetchone()[0]
   for limit,offset in((10,0),(20,0),(50,0),(100,0),(20,20),(20,max(0,total-20)),(20,total+20)):
    args=dict(start=ctx['start'],end=ctx['end'],codes=['1110'],detail='1110',offset=offset,limit=limit,total_lines=total)
    a=c.execute(BASELINE_SQL,args).fetchall();b=c.execute(candidate,args).fetchall()
    check('exact canonical rows '+role+' '+str(limit)+' '+str(offset),a==b)
   c.execute('ROLLBACK')
 if skip_oracle:return cases
 # Independent expected balances on real posted lines with repeated account legs.
 with ctx['connect']('lajur_pilot_a')as c:
  c.execute('BEGIN')
  try:
   actor,company=c.execute('SELECT *FROM lajur.konteks()').fetchone()
   c.execute("SELECT lajur.buat_rekening('1199','Kontrol saldo uji125','aset','debit','1100')")
   def post(day,lines):
    ident=uuid4()
    c.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(%s,%s,%s,'Independent ledger125 oracle',%s)",(ident,company,actor,Jsonb(lines)))
    c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(ident,day,ident))
   line=lambda code,debit=0,credit=0:dict(akun=code,debit=debit,kredit=credit)
   start=ctx['start'];end=ctx['end']
   post(start-timedelta(days=1),[line('1199',100),line('3100',credit=100)])
   post(start,[line('1199',20),line('3100',credit=20)])
   post(start+timedelta(days=1),[line('1199',30),line('1199',credit=5),line('3100',credit=25)])
   post(start+timedelta(days=2),[line('5600',7),line('1199',credit=7)])
   for i in range(1,9):post(start+timedelta(days=2+i),[line('1199',i),line('3100',credit=i)])
   post(end+timedelta(days=1),[line('1199',99),line('3100',credit=99)])
   c.execute('SET CONSTRAINTS ALL IMMEDIATE')
   params=dict(start=start,end=end,codes=['1199'],detail='1199',offset=0,limit=10,total_lines=12)
   first=c.execute(candidate,params).fetchall()
   second=c.execute(candidate,dict(params,offset=10)).fetchall()
   print('PERF119_LEDGER125_ORACLE_OBSERVED='+json.dumps(dict(columns=len(first[0])if first else 0,ordinals=[int(r[8])for r in first+second],deltas=[int(r[9])for r in first+second],totals=sorted(set(int(r[10])for r in first+second)))),flush=True)
   check('12 rows preserve repeated legs and exact ordinals',[int(r[8])for r in first+second]==list(range(1,13)))
   check('independent running balance includes both same-account legs',[int(r[9])for r in first+second]==[20,50,45,38,39,41,44,48,53,59,66,74])
   check('period total retains all rows and excludes later posting',all(int(r[10])==12 for r in first+second))
   selected=d.select(dict(awal=str(start),akhir=str(end),akun='1199',mode='expanded',per_page='20',baris_per_page='10',rincian='1199',baris='2'),end)
   report=d.read(c,selected);a=report.accounts[0]
   check('opening and whole-period summary exact',(a.opening,a.debit,a.credit,a.lines,a.closing)==(100,86,12,12,174))
   # Actual domain details executes the candidate by default in the built image.
   detail=d.details(c,selected,(a,))['1199']
   check('second-page carry and final running balances exact',detail.carry==159 and[a.opening+r.delta for r in detail.rows]==[166,174])
  finally:c.execute('ROLLBACK')
 return cases

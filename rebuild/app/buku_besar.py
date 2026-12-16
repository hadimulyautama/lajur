"""Read-only ledger: exact canonical lines, bounded accounts and movements."""
from dataclasses import dataclass
from datetime import date
from .laba_rugi import Period,period,minor,InvalidRange
from .sumber_nomor_jurnal import resolve
from .list_paging import size as preferred_size,SIZES,DEFAULT_SIZE

LINE_PAGE=DEFAULT_SIZE

class Invalid(ValueError):
    def __init__(self,message,field='form'):
        super().__init__(message);self.errors={field:message}

@dataclass(frozen=True)
class Selection:
    period:Period
    mode:str='compact'
    account:str=''
    show_empty:bool=False
    page:int=1
    detail:str=''
    line_page:int=1
    page_size:int=DEFAULT_SIZE
    line_size:int=DEFAULT_SIZE
    @property
    def limit(self):return self.page_size

def integer(value,field,maximum):
    try:n=int(value)
    except (ValueError,TypeError):raise Invalid('Nomor halaman tidak sah.',field) from None
    if str(n)!=value or not 1<=n<=maximum:raise Invalid('Nomor halaman di luar batas.',field)
    return n

def select(values,today):
    selected=period({k:values[k] for k in ('awal','akhir') if k in values},today)
    mode=values.get('mode','compact')
    if mode not in ('compact','expanded'):raise Invalid('Pilih Compact atau Expanded.','mode')
    account=values.get('akun','').strip();detail=values.get('rincian','').strip()
    if any(len(v)>100 or any(ord(c)<32 or ord(c)==127 for c in v) for v in (account,detail)):raise Invalid('Pilih akun yang sah.','akun')
    if values.get('kosong','0') not in ('0','1'):raise Invalid('Pilihan akun kosong tidak sah.')
    page=integer(values.get('halaman','1'),'halaman',10000)
    line_page=integer(values.get('baris','1'),'baris',100000)
    if line_page>1 and not detail:raise Invalid('Pilih akun untuk halaman transaksi.','baris')
    sizes=[]
    for key in ('per_page','baris_per_page'):
        n=integer(values.get(key,str(preferred_size())),key,100)
        if n not in SIZES:raise Invalid('Pilih 10, 20, 50, atau 100 baris.',key)
        sizes.append(n)
    return Selection(selected,mode,account,values.get('kosong','0')=='1',page,detail,line_page,*sizes)

SUMMARY_SQL="""
WITH amounts AS (
 SELECT b.akun,
   -- bigint sums use PostgreSQL's exact numeric result without per-row numeric casts.
   (COALESCE(sum(b.debit) FILTER(WHERE j.tanggal<%(start)s),0)
    -COALESCE(sum(b.kredit) FILTER(WHERE j.tanggal<%(start)s),0)) AS awal,
   COALESCE(sum(b.debit) FILTER(WHERE j.tanggal>=%(start)s),0) AS debit,
   COALESCE(sum(b.kredit) FILTER(WHERE j.tanggal>=%(start)s),0) AS kredit,
   count(*) FILTER(WHERE j.tanggal>=%(start)s) AS jumlah
 FROM lajur.jurnal j JOIN lajur.baris_jurnal b
 ON (b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE j.tanggal<=%(end)s AND (%(account)s='' OR b.akun=%(account)s)
 GROUP BY b.akun
), filtered AS (
 SELECT r.kode,r.nama,r.aktif,r.saldo_normal,COALESCE(a.awal,0) AS awal,
   COALESCE(a.debit,0) AS debit,COALESCE(a.kredit,0) AS kredit,COALESCE(a.jumlah,0) AS jumlah
 FROM lajur.rekening r LEFT JOIN amounts a ON a.akun=r.kode
 WHERE (%(account)s='' OR r.kode=%(account)s)
 AND (%(empty)s OR COALESCE(a.awal,0)<>0 OR COALESCE(a.debit,0)<>0 OR COALESCE(a.kredit,0)<>0)
)
SELECT *,count(*) OVER(),sum(debit) OVER(),sum(kredit) OVER()
FROM filtered ORDER BY kode LIMIT %(limit)s OFFSET %(offset)s
"""

@dataclass(frozen=True)
class Account:
    code:str
    name:str
    active:bool
    normal:str
    opening:int
    debit:int
    credit:int
    lines:int
    @property
    def closing(self):return self.opening+self.debit-self.credit

@dataclass(frozen=True)
class Report:
    accounts:tuple
    count:int
    debit:int
    credit:int

@dataclass(frozen=True)
class Movement:
    account:str
    journal:object
    day:date
    posted:object
    ordinal:int
    debit:int
    credit:int
    description:str
    number:int
    delta:int
    total_lines:int
    identity:dict

@dataclass(frozen=True)
class Detail:
    account:Account
    rows:tuple
    page:int
    carry:int
    limit:int=50
    @property
    def has_next(self):return self.page*self.limit<self.account.lines

DETAIL_SQL="""
WITH codes AS(SELECT unnest(%(codes)s::text[]) AS code),
picked AS MATERIALIZED(
 SELECT x.* FROM codes c CROSS JOIN LATERAL(
  SELECT b.akun,j.perusahaan_id,j.id,j.tanggal,j.diposting_pada,b.urutan,b.debit,b.kredit,j.keterangan
  FROM lajur.jurnal j JOIN lajur.baris_jurnal b
   ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
  WHERE j.tanggal BETWEEN %(start)s AND %(end)s AND b.akun=c.code
  ORDER BY j.tanggal,j.diposting_pada,j.id,b.urutan
  LIMIT %(limit)s OFFSET CASE WHEN c.code=%(detail)s THEN %(offset)s ELSE 0 END
 )x
),boundary AS(
 SELECT DISTINCT ON(akun) akun,tanggal,diposting_pada,id,urutan
 FROM picked ORDER BY akun,tanggal,diposting_pada,id,urutan
),controls AS(
 -- The complete row count already belongs to the account summary in this RR
 -- snapshot. Only later pages need a prefix sum; page one has a zero prefix.
 SELECT p.akun,0::bigint AS prior_rows,0::numeric AS prior_delta
 FROM boundary p WHERE p.akun<>%(detail)s OR %(offset)s=0
 UNION ALL
 SELECT b.akun,count(*) AS prior_rows,
  COALESCE(sum(b.debit::numeric-b.kredit::numeric),0) AS prior_delta
 FROM lajur.jurnal j JOIN lajur.baris_jurnal b
  ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
 JOIN boundary p ON p.akun=b.akun
 WHERE p.akun=%(detail)s AND %(offset)s>0
  AND j.tanggal BETWEEN %(start)s AND %(end)s
  AND(j.tanggal,j.diposting_pada,j.id,b.urutan)<(p.tanggal,p.diposting_pada,p.id,p.urutan)
 GROUP BY b.akun
)
SELECT p.akun,p.id,p.tanggal,p.diposting_pada,p.urutan,p.debit,p.kredit,
 COALESCE(NULLIF(m.baris->(p.urutan-1)->>'deskripsi',''),
          NULLIF(prev.baris->(p.urutan-1)->>'deskripsi',''),p.keterangan) AS deskripsi,
 t.prior_rows+row_number() OVER w AS nomor_baris,
 t.prior_delta+sum(p.debit::numeric-p.kredit::numeric)
  OVER(w ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS mutasi_berjalan,
 %(total_lines)s::bigint AS jumlah_baris
FROM picked p JOIN controls t ON t.akun=p.akun
LEFT JOIN lajur.jurnal_manual m ON(m.perusahaan_id,m.jurnal_id)=(p.perusahaan_id,p.id)
LEFT JOIN lajur.jurnal_manual rev ON(rev.perusahaan_id,rev.pembalik_id)=(p.perusahaan_id,p.id)
LEFT JOIN lajur.jurnal_manual prev ON(prev.perusahaan_id,prev.id)=(rev.perusahaan_id,rev.asal_id)
WINDOW w AS(PARTITION BY p.akun ORDER BY p.tanggal,p.diposting_pada,p.id,p.urutan)
ORDER BY p.akun,nomor_baris
"""

def budget(conn):
    conn.execute("SET LOCAL statement_timeout='3s'")
    conn.execute("SET LOCAL lock_timeout='500ms'")

def read(conn,selected):
    budget(conn)
    if selected.account and not conn.execute('SELECT kode FROM lajur.rekening WHERE kode=%s',(selected.account,)).fetchone():raise Invalid('Akun tidak tersedia di perusahaan ini.','akun')
    params=dict(start=selected.period.start,end=selected.period.end,account=selected.account,empty=selected.show_empty,limit=selected.limit,offset=(selected.page-1)*selected.limit)
    records=conn.execute(SUMMARY_SQL,params).fetchall()
    if not records:
        if selected.page>1:raise Invalid('Halaman akun tidak tersedia.','halaman')
        return Report((),0,0,0)
    rows=[];seen=set()
    for code,name,active,normal,opening,debit,credit,lines,count,total_dr,total_cr in records:
        opening,debit,credit,lines=map(minor,(opening,debit,credit,lines))
        if code in seen or min(debit,credit,lines)<0 or normal not in ('debit','kredit'):raise ValueError('Rincian akun tidak konsisten.')
        seen.add(code);rows.append(Account(code,name,active,normal,opening,debit,credit,lines))
    return Report(tuple(rows),minor(records[0][8]),minor(records[0][9]),minor(records[0][10]))

def details(conn,selected,accounts):
    if not accounts:return {}
    budget(conn)
    bycode={a.code:a for a in accounts}
    if len(bycode)>1:raise ValueError('Rincian dimuat satu akun per permintaan.')
    for a in accounts:
        page=selected.line_page if a.code==selected.detail else 1
        if page>1 and (page-1)*selected.line_size>=a.lines:raise Invalid('Halaman transaksi tidak tersedia.','baris')
    params=dict(start=selected.period.start,end=selected.period.end,codes=list(bycode),detail=selected.detail,offset=(selected.line_page-1)*selected.line_size,limit=selected.line_size,total_lines=accounts[0].lines)
    records=conn.execute(DETAIL_SQL,params).fetchall()
    identities=resolve(conn,list({r[1] for r in records}))
    groups={code:[] for code in bycode}
    for code,journal,day,posted,ordinal,debit,credit,description,number,delta,total in records:
        debit,credit,number,delta,total=map(minor,(debit,credit,number,delta,total))
        if code not in bycode or min(debit,credit)<0 or number<1 or total!=bycode[code].lines:raise ValueError('Mutasi akun tidak konsisten.')
        groups[code].append(Movement(code,journal,day,posted,int(ordinal),debit,credit,description,number,delta,total,identities.get(journal,{})))
    result={}
    for code,a in bycode.items():
        rows=groups[code];page=selected.line_page if code==selected.detail else 1
        offset=(page-1)*selected.line_size
        if len(rows)!=min(selected.line_size,max(0,a.lines-offset)) or any(r.number!=offset+i for i,r in enumerate(rows,1)):
            raise ValueError('Mutasi akun belum lengkap.')
        if a.lines and not rows:raise ValueError('Mutasi akun belum lengkap.')
        carry=a.opening+(rows[0].delta-rows[0].debit+rows[0].credit if rows else 0)
        result[code]=Detail(a,tuple(rows),page,carry,selected.line_size)
    return result

def account(conn,code,selected):
    from dataclasses import replace
    report=read(conn,replace(selected,account=code,show_empty=True,page=1))
    if not report.accounts:raise Invalid('Akun tidak tersedia di perusahaan ini.','akun')
    return report.accounts[0]

def choices(conn,query=''):
    if len(query)>100 or any(ord(c)<32 for c in query):raise Invalid('Pencarian akun tidak sah.','akun')
    return conn.execute("""SELECT kode,nama,aktif FROM lajur.rekening
      WHERE strpos(lower(kode),lower(%s))>0 OR strpos(lower(nama),lower(%s))>0
      ORDER BY kode LIMIT 40""",(query,query)).fetchall()

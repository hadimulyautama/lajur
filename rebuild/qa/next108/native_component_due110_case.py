"""NEW positive-due component proof; synthetic DB realtime only, no production change."""
import asyncio,calendar,json,math,os,stat,time
from dataclasses import replace
from datetime import datetime,time as day_time,timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo
CLOCK=Path('/qa-clock-state/offset')
def advance(day):
 assert os.getenv('ASSET110_TEMPORAL_REVIEW')=='OWNED_SYNTHETIC_PG_ONLY'
 st=CLOCK.stat();assert st.st_uid==os.geteuid()and stat.S_ISREG(st.st_mode)and not CLOCK.is_symlink()and not CLOCK.parent.is_symlink()
 n=math.ceil(datetime.combine(day,day_time(12),ZoneInfo('Asia/Jakarta')).timestamp()-time.time())
 assert 0<=n<=90*86400 and n>=int(CLOCK.read_text())
 p=CLOCK.parent/'offset.next';assert not p.exists();p.write_text(str(n)+'\n');p.chmod(0o600);os.replace(p,CLOCK);return n
def run(ctx):
 import psycopg
 from psycopg import sql
 from psycopg.types.json import Jsonb
 import native_startup75 as setup
 from app import aset_susut62_runner as runner,jadwal_runner as engine
 assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and not os.environ.get('LD_PRELOAD')and int(CLOCK.read_text())==0
 assert ctx['catalogue_sha256']=='07b14090b4fabbbf90bcc29494e668eb41d743456195dbbf2b8ecfa864015c56'
 assert ctx['reference']['source_sha256']=='6ae637e423b65e0d80410d8deb07087e98b207640c443a85c8001408270d9051'
 read,write,purchase,check,ledger=[ctx[k]for k in ['read','write','purchase','check','ledger']]
 role,company,actor,today=[ctx[k]for k in ['role','company','actor','today']]
 source=purchase(12_000_000_000)
 with setup.admin()as c:
  parent,acquisition=c.execute('SELECT aset_id,perolehan_id FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(%s,%s,%s)',(company,source['doc'],source['unit'])).fetchone()
  system_role,system_actor=c.execute('SELECT role_name::text,pengguna_id FROM lajur.eksekutor_perusahaan41 WHERE perusahaan_id=%s',(company,)).fetchone()
  first,second=c.execute('SELECT lajur.tanggal_susut63(%s::date,1),lajur.tanggal_susut63(%s::date,2)',(today,today)).fetchone()
  for day in(first,second):
   if not c.execute('SELECT EXISTS(SELECT FROM lajur.periode WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir)',(company,day)).fetchone()[0]:
    # Structural fixture setup only; no closed-state or financial-history fabrication.
    c.execute('INSERT INTO lajur.periode(id,perusahaan_id,awal,akhir,terbuka)VALUES(%s,%s,%s,%s,true)',(uuid4(),company,day.replace(day=1),day.replace(day=calendar.monthrange(day.year,day.month)[1])))
 write(role,'SELECT lajur.simpan_profil_akun_aset62(%s,%s,1,%s)',(parent,uuid4(),Jsonb(dict(akun_aset='1500',akun_dp='1420',akun_utang='2100',akun_beban='5600',akun_akumulasi='1590',referensi='Profil QA komponen'))))
 row=read(role,'SELECT revisi,nomor,nama,kategori,catatan FROM lajur.aset_register WHERE id=%s',(parent,))
 write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'ubah_info',%s)",(parent,row[0],uuid4(),Jsonb(dict(nomor=row[1],nama=row[2],kategori=row[3],catatan=row[4],mode='dengan'))))
 rev=read(role,'SELECT revisi FROM lajur.aset_register WHERE id=%s',(parent,))[0]
 write(role,"SELECT lajur.simpan_aset_register62(%s,%s,%s,'catat_siap',%s)",(parent,rev,uuid4(),Jsonb(dict(tanggal=str(today)))))
 def book():return read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'buku_penyesuaian','{}',NULL)",(acquisition,))[0]
 def apply(data):
  p=read(role,"SELECT lajur.snapshot_perolehan_aset62(%s,NULL,'penyesuaian',%s,NULL)",(acquisition,Jsonb(data)))[0]
  return write(role,"SELECT lajur.simpan_aset_register62(%s,0,%s,'penyesuaian',%s)",(parent,uuid4(),Jsonb(dict(input=data,fingerprint=p['fingerprint']))))[0]
 ids=[uuid4(),uuid4()];before=ledger()
 p=dict(versi='0',jenis='pisah_komponen',efektif=str(today),alasan='Alokasi komponen QA',referensi='Kebijakan buku sintetis eksplisit',jumlah_komponen='2')
 for i,ident in enumerate(ids):
  for k,v in dict(id=str(ident),nama='Komponen '+str(i+1),biaya='60000000.00',akumulasi='0',residu='0',umur='60',mulai='').items():p[f'c{i}_{k}']=v
 apply(p)
 check('partition120million keeps one parent and no journal or automatic start',ledger()==before and book()['cost']==12_000_000_000 and all(x['start']is None for x in book()['components']))
 # Genuine engine/Spec due, run, registry and heartbeat; only the fixture metadata
 # port checks its independently source-compiled actual guard as setup owner.
 # Never a returnTrue stub or claim of final production startup/identity ACL.
 async def ready(c):return await(await c.execute("SELECT lajur.kontrak_penyesuaian_aset(),current_setting('server_version_num')")).fetchone()==('asset-adjustment/prospective-components/v1','180007')
 spec=replace(runner.spec(),ready=ready)
 async def connect(who=None):
  c=await psycopg.AsyncConnection.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',connect_timeout=3)
  if who:
   await c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(who)));await c.commit()
  class Observed:
   def __getattr__(self,name):return getattr(c,name)
   async def execute(self,*args,**kwargs):
    try:return await c.execute(*args,**kwargs)
    except psycopg.Error as exc:
     print('NEXT110_COMPONENT_SQLSTATE='+json.dumps(dict(sqlstate=exc.sqlstate,system_connection=who is not None)),flush=True)
     raise
  return Observed()
 async def one():return await engine.tick(engine.State(),asyncio.Event(),spec,connect=connect)
 def tick():return asyncio.run(one())
 def valid(x):return not x.get('not_ready')and not x['errors']and not x['timed_out']
 x=tick();check('actual worker does not select or post unstarted components',valid(x)and x['selected']==x['committed']==0 and ledger()==before)
 apply(dict(versi=str(book()['version']),jenis='mulai_komponen',efektif=str(today),alasan='Mulai manual komponen pertama',referensi='Aktivasi QA eksplisit',komponen=str(ids[0]),mulai=str(today)))
 check('manual start leaves GL unchanged and other component unstarted',ledger()==before and sum(x['start']is not None for x in book()['components'])==1)
 x=tick();check('actual worker does not post future twentieth early',valid(x)and x['selected']==x['committed']==0 and ledger()==before)
 with setup.admin()as c:
  root,version=c.execute('SELECT c.akar,r.versi FROM lajur.komponen_penyesuaian_aset_kandidat c JOIN lajur.revisi_penyesuaian_aset_kandidat r ON(r.perusahaan_id,r.aset_id)=(c.perusahaan_id,c.aset_id)WHERE(c.perusahaan_id,c.aset_id,c.id)=(%s,%s,%s)ORDER BY r.versi DESC LIMIT 1',(company,parent,ids[0])).fetchone()
  c.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(actor,))
 def facts():
  with setup.admin()as c:
   rows=c.execute('SELECT ordinal,tanggal,jumlah,jurnal_id,pengguna_id FROM lajur.pelaksanaan_komponen_aset_kandidat WHERE(perusahaan_id,aset_id)=(%s,%s)ORDER BY ordinal',(company,parent)).fetchall()
   a=c.execute("SELECT coalesce(sum(debit-kredit)FILTER(WHERE akun='1500'),0),coalesce(sum(kredit-debit)FILTER(WHERE akun='1590'),0),coalesce(sum(kredit-debit)FILTER(WHERE akun='2100'),0),coalesce(sum(debit-kredit)FILTER(WHERE akun='1110'),0),coalesce(sum(debit-kredit),0)FROM lajur.baris_jurnal WHERE perusahaan_id=%s",(company,)).fetchone()
   b=c.execute("SELECT md5(coalesce(string_agg(row_to_json(x)::text,'|'ORDER BY row_to_json(x)::text),''))FROM(SELECT *FROM lajur.baris_jurnal WHERE perusahaan_id=%s)x",(ctx['other_company'],)).fetchone()[0]
   return rows,a,b
 opening=facts();offsets=[advance(first)]
 with setup.admin()as c:assert c.execute("SELECT(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date").fetchone()==(first,)
 async def race():return await asyncio.gather(one(),one())
 raced=asyncio.run(race());rows,a,b=facts()
 print('NEXT110_COMPONENT_RACE='+json.dumps(dict(workers=raced,entries=len(rows),ordinals=[x[0]for x in rows]),default=str),flush=True)
 check('concurrent actual System workers post first twentieth once after creator disabled',all(map(valid,raced))and len(rows)==1 and rows[0][:3]==(1,first,100_000_000)and rows[0][3]is not None and rows[0][4]==system_actor)
 old=ledger();write(system_role,'SELECT lajur.jalankan_susut_aset62(%s,%s,1,%s)',(root,version,uuid4()))
 check('public System dispatcher replay cannot duplicate first journal',ledger()==old and facts()[0]==rows)
 x=tick();check('same-date worker retry cannot consume next ordinal',valid(x)and x['committed']==0 and facts()[0]==rows)
 offsets.append(advance(second));x=tick();rows,a,b=facts()
 check('next month actual worker posts second twentieth without manual posting',valid(x)and x['committed']==1 and len(rows)==2 and rows[1][:3]==(2,second,100_000_000)and rows[1][4]==system_actor)
 check('independent GL oracle cost120 accumulated2 book118million with AP/cash unchanged',a==(12_000_000_000,200_000_000,12_000_000_000,opening[1][3],0)and a[0]-a[1]==11_800_000_000)
 with setup.admin()as c:
  n=c.execute('SELECT count(*)FROM lajur.pelaksanaan_komponen_aset_kandidat WHERE(perusahaan_id,komponen_id)=(%s,%s)',(company,ids[1])).fetchone()[0]
  registers=c.execute('SELECT count(*)FROM lajur.aset_register WHERE(perusahaan_id,id)=(%s,%s)',(company,parent)).fetchone()[0]
 check('unstarted component has zero entries and parent register stays one',n==0 and registers==1)
 check('second tenant ledger unchanged through both dates',b==opening[2])
 x=tick();check('final actual worker scan is idempotent',valid(x)and x['selected']==x['committed']==0 and facts()[0]==rows)
 with setup.admin()as c:n=c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
 check('worker releases all fixture DB connections',n==0)
 return dict(scope='DISPOSABLE_DB_TIME_ACTUAL_ENGINE_PUBLIC_WRITER_NOT_FINAL_STARTUP',initial_db_day=str(today),first_due=str(first),second_due=str(second),real_utc=datetime.now(timezone.utc).isoformat(),clock_offsets=offsets,parent=str(parent),company=str(company),journals=[str(x[3])for x in rows],cost_minor=a[0],accumulated_minor=a[1],book_minor=a[0]-a[1],checks=len(ctx['checks']))

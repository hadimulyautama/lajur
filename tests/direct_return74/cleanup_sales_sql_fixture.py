"""Close this completed SQL QA lab after private evidence+dump verification.
No source helper, Beta, image, volume, unrelated process or credential is removed.
"""
from pathlib import Path
import hashlib,io,json,os,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-unbilled1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_UNBILLED74_BASIC_LIFECYCLE_QA_DONE'
o=Q/'UNBILLED74-SQL-CLEANUP.json';assert not o.exists()
qa=Q/'QA-INVOICE-UNBILLED74.json';assert hashlib.sha256(qa.read_bytes()).hexdigest()=='a0db57239452037e328e0e326eeaa2bb8e82e925e8581e9965f1d6c1839b29e7'
q=json.loads(qa.read_text());assert q['status']=='PASS_ACTUAL_SQL_INVOICE_UNBILLED_INTERACTION_AND_INVOICE_WRAPPER_LIFECYCLE'and q['operation']==m['operation']and q['current']is None
life=json.loads((Q/'UNBILLED74-CORRECTION-SCENARIO.json').read_text());assert life['status']=='PASS_TYPED_UNBILLED_CORRECTION_DELETE_REPLAY_AND_DEFERRED_ROLLBACK_SQL_ONLY'and life['fault_metadata']['restored_exact']is True
cid=m['container'];assert cid=='63e654b0065c5fa0da5776ac89ab597a589f8f5a4f3a479e642216010abf0576'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];labels=meta['Config']['Labels'];assert labels['lajur.operation']==m['operation']and labels['lajur.owner']=='root'and labels['lajur.fixture']=='synthetic'and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
child=r'''import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('SET TRANSACTION READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,)
 assert c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,)
 assert c.execute("SELECT procost FROM pg_proc WHERE oid='lajur._snapshot_koreksi_retur_inti74(uuid,uuid,uuid,integer,text,jsonb,uuid,bigint,bigint,bigint,text)'::regprocedure").fetchone()==(100,)
 c.execute('SELECT lajur._kontrak_lot72()');facts={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();facts[name]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 assert len(facts)==213
print(json.dumps(dict(status='PASS_COMPLETED_SQL_LAB_DRAINED',facts=facts,other_clients=0,prepared=0,cost_restored=True,lot_contract_verified=True),default=str))
'''
x=subprocess.run(d+['exec','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=45);assert x.returncode==0,x.stderr
check=json.loads(x.stdout);r=dict(status='INTENT_ARCHIVE_AND_REMOVE_COMPLETED_SQL_FIXTURE',container=cid,operation=m['operation'],check=check,full_ci=False,beta_touched=False)
def save():o.write_text(json.dumps(r,indent=2)+'\n')
save()
dump=subprocess.check_output(d+['exec','-u','postgres',cid,'/usr/lib/postgresql/18/bin/pg_dump','--format=custom','--dbname=postgres'],timeout=45);assert dump.startswith(b'PGDMP')
roles=subprocess.check_output(d+['exec','-u','postgres',cid,'/usr/lib/postgresql/18/bin/pg_dumpall','--roles-only','--no-role-passwords'],timeout=25);assert b'PASSWORD 'not in roles
members={'final-synthetic.dump':dump,'roles-without-passwords.sql':roles,'final-facts.json':json.dumps(check,indent=2).encode()}
for p in sorted(Q.iterdir()):
 if p.is_file()and(p.name.startswith(('UNBILLED74-','HISTORY74-BEFORE-','PIN-UNBILLED74','QA-INVOICE-UNBILLED74'))or p.name==mp.name):
  assert 'auth'not in p.name.lower()and 'private'not in p.name.lower();members['evidence/'+p.name]=p.read_bytes()
for p in sorted((W/'backend/migrations').glob('0074_sales_*.sql')):members['source/'+p.name]=p.read_bytes()
for p in sorted((W/'tests/direct_return74').glob('*sales*.py')):members['qa-source/'+p.name]=p.read_bytes()
archive=W.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives/shared-core74-unbilled-sql1-proof.tar';assert not archive.exists()
pins={n:hashlib.sha256(v).hexdigest()for n,v in members.items()}
with archive.open('xb')as stream:
 os.chmod(archive,0o600)
 with tarfile.open(fileobj=stream,mode='w')as tf:
  for name,data in members.items():
   info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o600;tf.addfile(info,io.BytesIO(data))
with tarfile.open(archive)as tf:
 seen={}
 for member in tf:
  assert member.isfile()and member.name in pins;seen[member.name]=hashlib.sha256(tf.extractfile(member).read()).hexdigest()
 assert seen==pins
r.update(status='PRIVATE_SQL_PROOF_ARCHIVE_VERIFIED',archive=str(archive),archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),archive_bytes=archive.stat().st_size,dump_sha256=hashlib.sha256(dump).hexdigest(),member_hashes=pins,credentials_excluded=True,restore_tested=False);save()
subprocess.run(d+['stop','--time','10',cid],capture_output=True,check=True,timeout=20);r['status']='OWNED_SQL_FIXTURE_STOPPED';save()
subprocess.run(d+['rm',cid],capture_output=True,check=True,timeout=15);assert subprocess.run(d+['inspect',cid],capture_output=True).returncode!=0
r.update(status='PASS_FINISHED_UNBILLED_SQL_FIXTURE_ARCHIVED_AND_REMOVED',removed=True);save();m.update(status='CLOSED_AFTER_UNBILLED_SQL_QA',removed=True,cleanup_receipt=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({k:r[k]for k in ('status','container','operation','archive_sha256','archive_bytes','dump_sha256','credentials_excluded','restore_tested')}))

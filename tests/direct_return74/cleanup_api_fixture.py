"""Archive and remove ONLY the completed API1 synthetic runtime after proof checks."""
from pathlib import Path
import json,hashlib,subprocess,io,tarfile,os
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-api1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_API74_REFERENCE_FIXED_READY_FOR_RESUME';o=Q/'API74-CLEANUP.json';assert not o.exists()
life=json.loads((Q/'API74-LIFECYCLE-CONTINUE2.json').read_text());legacy=json.loads((Q/'API74-LEGACY-REFERENCE-DELTA.json').read_text());assert life['status']=='PASS_ACTUAL_TYPED_API_LIFECYCLE_EXACT_STATUS_AND_REPLAY'and life['current']is None and legacy['status']=='PASS_LEGACY_INVOICE_RETURN_MULTILINE_REFERENCE_DELTA'and legacy['current']is None
cid=m['container'];assert cid=='98577351b2f82c709e4df3bfafd65361d696aa26ab95c31e284fe7ba39575d6d';d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['Config']['Labels']['lajur.owner']=='root'and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
child=r'''import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('SET TRANSACTION READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,);assert c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,)
 assert c.execute('SELECT count(*)FROM(SELECT jurnal_id FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit))q').fetchone()==(0,)
 c.execute('SELECT lajur._kontrak_lot72()');body=c.execute("SELECT prosrc FROM pg_proc WHERE oid='lajur._pin_instalasi_lot72()'::regprocedure").fetchone()[0];assert hashlib.sha256(body.encode()).hexdigest()=='e4296d7bdfecad245097d762ed660ed99ccf9a61404be1399627e41ed5f4c8f3'
 facts={}
 for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();facts[name]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 assert len(facts)==213
 print(json.dumps(dict(status='PASS_API1_DRAINED_BALANCED',other_clients=0,prepared=0,all_journals_balanced=True,pin_verified=True,facts=facts)))
'''
x=subprocess.run(d+['exec','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=45);assert x.returncode==0,x.stderr;check=json.loads(x.stdout);r=dict(status='INTENT_ARCHIVE_REMOVE_API1',operation=m['operation'],container=cid,check=check,full_ci=False,beta_touched=False)
def save():o.write_text(json.dumps(r,indent=2)+'\n')
save();dump=subprocess.check_output(d+['exec','-u','postgres',cid,'/usr/lib/postgresql/18/bin/pg_dump','--format=custom','--dbname=postgres'],timeout=45);assert dump.startswith(b'PGDMP');roles=subprocess.check_output(d+['exec','-u','postgres',cid,'/usr/lib/postgresql/18/bin/pg_dumpall','--roles-only','--no-role-passwords'],timeout=20);assert b'PASSWORD 'not in roles
members={'final-synthetic.dump':dump,'roles-without-passwords.sql':roles,'final-facts.json':json.dumps(check,indent=2).encode()}
for p in sorted(Q.iterdir()):
 if p.is_file()and(p.name.startswith(('API74-','PIN-API74-'))or p.name==mp.name):
  assert 'auth'not in p.name.lower()and 'private'not in p.name.lower();members['evidence/'+p.name]=p.read_bytes()
for p in sorted((W/'backend/migrations').glob('0074_sales*.sql')):members['source/'+p.name]=p.read_bytes()
for p in sorted((W/'tests/direct_return74').glob('*api*.py')):members['qa-source/'+p.name]=p.read_bytes()
archive=W.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives/shared-core74-api1-proof.tar';assert not archive.exists();pins={n:hashlib.sha256(b).hexdigest()for n,b in members.items()}
with archive.open('xb')as stream:
 os.chmod(archive,0o600)
 with tarfile.open(fileobj=stream,mode='w')as tf:
  for name,value in members.items():i=tarfile.TarInfo(name);i.size=len(value);i.mode=0o600;tf.addfile(i,io.BytesIO(value))
with tarfile.open(archive)as tf:assert {m.name:hashlib.sha256(tf.extractfile(m).read()).hexdigest()for m in tf}==pins
r.update(status='API1_PRIVATE_ARCHIVE_VERIFIED',archive=str(archive),archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),archive_bytes=archive.stat().st_size,dump_sha256=hashlib.sha256(dump).hexdigest(),member_hashes=pins,credentials_excluded=True,restore_tested=False);save()
subprocess.run(d+['stop','--time','10',cid],check=True,capture_output=True,timeout=20);r['status']='API1_STOPPED';save();subprocess.run(d+['rm',cid],check=True,capture_output=True,timeout=15);assert subprocess.run(d+['inspect',cid],capture_output=True).returncode!=0
r.update(status='PASS_API1_FINISHED_ARCHIVED_REMOVED',removed=True);save();m.update(status='CLOSED_API1_SQL_QA_ARCHIVED_REMOVED',removed=True,cleanup_receipt=o.name);mp.write_text(json.dumps(m,indent=2)+'\n');print(json.dumps({k:r[k]for k in ['status','operation','container','archive_sha256','archive_bytes','dump_sha256','credentials_excluded','restore_tested']}))

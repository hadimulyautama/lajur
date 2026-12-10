"""Close completed asset/System/browser lab after source rehearsal rollback.
Preserve all unique evidence and a private logical dump; no restore claim here.
"""
from pathlib import Path
import hashlib,io,json,os,subprocess,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';mp=Q/'FIXTURE74-SOURCE73-system1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';cid=m['container'];assert cid=='98ab71f07b6de5eb535d529d32986904c5c25d748ec830f50088f8ddff94cffc';o=Q/'ASSET74-SYSTEM-BROWSER-CLEANUP.json';assert not o.exists()
for name in ['browser/ASSET74-INDEPENDENT.json','browser/ASSET74-READONLY-FOLLOWUP.json','browser/ASSET74-PRESENTATION3-P2-READONLY.json','HTTP74-RUNTIME-DRAIN.json','ASSET74-REAL-SYSTEM-RETURN-GUARD.json']:
 assert json.loads((Q/name).read_text())['status'].startswith('PASS_')
rehearsal=json.loads((Q/'UNBILLED74-SOURCE-REHEARSAL-v2.json').read_text());assert rehearsal['status']=='PASS_INACTIVE_UNBILLED_SOURCE_SCHEMA_ROLLBACK_ONLY'and rehearsal['all_table_rows_sequences_functions_registry_unchanged'];d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Id']==cid and meta['Config']['Labels']['lajur.owner']=='root'and meta['Config']['Labels']['lajur.operation']==m['operation']and meta['Config']['Labels']['lajur.fixture']=='synthetic'and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
child='''import json,sys,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
expected=json.loads(sys.stdin.read())
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('SET TRANSACTION READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,);assert c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,)
 for table,fact in expected['tables'].items():
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(table))).fetchall();assert len(rows)==fact['rows']and hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()==fact['sha256']
 assert c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0]==expected['functions'];assert c.execute('SELECT lajur.registri_inti_keuangan74()').fetchone()[0]==expected['registry']
 assert c.execute("SELECT to_regprocedure('lajur._kuota_pengiriman_belum_tagih74(uuid,uuid,bigint,uuid,uuid)')IS NULL").fetchone()==(True,)
 print(json.dumps(dict(tables_unchanged=len(expected['tables']),other_clients=0,prepared=0,unbilled_source_not_installed=True,journals=c.execute('SELECT count(*)FROM lajur.jurnal').fetchone()[0])))
''';x=subprocess.run(d+['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(rehearsal['after']).encode(),capture_output=True,check=True,timeout=60);facts=json.loads(x.stdout);assert facts['journals']==83
r=dict(status='INTENT_ARCHIVE_COMPLETED_ASSET_SYSTEM_BROWSER_LAB',container=cid,operation=m['operation'],facts=facts,full_ci=False,beta_touched=False,restore_tested=False)
def save():o.write_text(json.dumps(r,indent=2)+'\n')
save();raw=subprocess.check_output(d+['exec','-u','postgres',cid,'/usr/lib/postgresql/18/bin/pg_dump','--format=custom','--dbname=postgres'],timeout=60);assert raw.startswith(b'PGDMP');roles=subprocess.check_output(d+['exec','-u','postgres',cid,'/usr/lib/postgresql/18/bin/pg_dumpall','--roles-only','--no-role-passwords'],timeout=20);assert b'PASSWORD 'not in roles
files=[p for p in sorted(Q.rglob('*'))if p.is_file()and p!=o and'tmp'not in p.relative_to(Q).parts];assert not any(p.is_symlink()or'auth.private'in p.name or p.suffix in ['.key','.pem']for p in files);pins={str(p.relative_to(Q)):hashlib.sha256(p.read_bytes()).hexdigest()for p in files};extra={'asset-system74-final.dump':raw,'roles-no-passwords.sql':roles};pins.update({name:hashlib.sha256(value).hexdigest()for name,value in extra.items()});a=W.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives/shared-core74-asset-system-browser1-proof.tar';assert not a.exists()
with a.open('xb')as stream:
 os.chmod(a,0o600)
 with tarfile.open(fileobj=stream,mode='w')as t:
  for p in files:t.add(p,arcname=str(p.relative_to(Q)),recursive=False)
  for name,value in extra.items():e=tarfile.TarInfo(name);e.size=len(value);e.mode=0o600;t.addfile(e,io.BytesIO(value))
with tarfile.open(a)as t:
 for member in t:assert member.isfile()and hashlib.sha256(t.extractfile(member).read()).hexdigest()==pins[member.name]
r.update(status='ARCHIVE_VERIFIED_BEFORE_CLEANUP',archive=str(a),archive_sha256=hashlib.sha256(a.read_bytes()).hexdigest(),archive_bytes=a.stat().st_size,files=pins);save();subprocess.run(d+['stop','--time','10',cid],capture_output=True,check=True,timeout=20);subprocess.run(d+['rm',cid],capture_output=True,check=True,timeout=15);x=subprocess.run(d+['container','inspect',cid],capture_output=True,text=True);assert x.returncode!=0 and'No such container'in x.stderr
r.update(status='PASS_COMPLETED_ASSET_SYSTEM_BROWSER_LAB_REMOVED',removed=True);save();m.update(status='CLOSED_AFTER_ASSET_SYSTEM_BROWSER_QA',removed=True,cleanup_receipt=str(o));mp.write_text(json.dumps(m,indent=2)+'\n');print(json.dumps({k:r[k]for k in ['status','container','archive_sha256','archive_bytes','facts','restore_tested']}))
